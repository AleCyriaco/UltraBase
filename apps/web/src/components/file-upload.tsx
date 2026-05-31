"use client";

import { useState, useRef } from "react";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";

interface UploadedFile {
  id: string;
  name: string;
  size: number;
  mime_type: string;
  bucket: string;
  created_at: string;
}

interface FileUploadProps {
  bucket?: string;
  onUpload?: (file: UploadedFile) => void;
}

export function FileUpload({ bucket = "default", onUpload }: FileUploadProps) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const supabase = createClient();

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);

    const {
      data: { session },
    } = await supabase.auth.getSession();

    if (!session) {
      setError("Not authenticated");
      setUploading(false);
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`/api/storage/upload?bucket=${bucket}`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${session.access_token}`,
      },
      body: formData,
    });

    if (!res.ok) {
      const data = await res.json();
      setError(data.detail || "Upload failed");
    } else {
      const uploaded = await res.json();
      setFiles((prev) => [uploaded, ...prev]);
      onUpload?.(uploaded);
    }

    setUploading(false);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-4">
        <input
          ref={fileInputRef}
          type="file"
          onChange={handleUpload}
          className="hidden"
          id="file-upload"
        />
        <Button
          variant="outline"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
        >
          {uploading ? "Uploading..." : "Upload File"}
        </Button>
        <span className="text-xs text-zinc-500">
          Bucket: {bucket}
        </span>
      </div>

      {error && (
        <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
      )}

      {files.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-medium text-zinc-600 dark:text-zinc-400">
            Uploaded Files
          </h3>
          {files.map((file) => (
            <div
              key={file.id}
              className="flex items-center justify-between rounded border border-zinc-200 px-3 py-2 dark:border-zinc-800"
            >
              <div>
                <p className="text-sm text-black dark:text-zinc-50">
                  {file.name}
                </p>
                <p className="text-xs text-zinc-500">
                  {formatSize(file.size)} · {file.mime_type || "unknown"}
                </p>
              </div>
              <span className="text-xs text-zinc-400">
                {new Date(file.created_at).toLocaleTimeString()}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
