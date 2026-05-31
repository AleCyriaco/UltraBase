"use client";

import { useEffect, useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface TableRow {
  [key: string]: unknown;
}

export default function TablesPage({
  params,
}: {
  params: Promise<{ projectId: string }>;
}) {
  const [tables, setTables] = useState<string[]>([]);
  const [selectedTable, setSelectedTable] = useState<string | null>(null);
  const [rows, setRows] = useState<TableRow[]>([]);
  const [columns, setColumns] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [showInsert, setShowInsert] = useState(false);
  const [insertData, setInsertData] = useState<Record<string, string>>({});
  const [inserting, setInserting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const supabase = createClient();

  useEffect(() => {
    params.then(() => {
      fetchTables();
    });
  }, []);

  const fetchTables = async () => {
    const {
      data: { session },
    } = await supabase.auth.getSession();

    if (!session) return;

    // Use PostgREST to list tables via the public schema
    // We query information_schema through a direct Supabase RPC or use the REST API
    // For simplicity, we'll use the Supabase client to list known tables
    const { data, error } = await supabase
      .from("information_schema.tables")
      .select("table_name")
      .eq("table_schema", "public")
      .eq("table_type", "BASE TABLE");

    if (!error && data) {
      setTables(data.map((t: { table_name: string }) => t.table_name));
    }
    setLoading(false);
  };

  const fetchRows = async (tableName: string) => {
    setSelectedTable(tableName);
    setLoading(true);

    const { data, error } = await supabase
      .from(tableName)
      .select("*")
      .limit(100);

    if (!error && data) {
      setRows(data);
      if (data.length > 0) {
        setColumns(Object.keys(data[0]));
      } else {
        setColumns([]);
      }
    }
    setLoading(false);
  };

  const handleInsert = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTable) return;
    setInserting(true);
    setError(null);

    const { error: insertError } = await supabase
      .from(selectedTable)
      .insert(insertData);

    if (insertError) {
      setError(insertError.message);
    } else {
      setShowInsert(false);
      setInsertData({});
      fetchRows(selectedTable);
    }
    setInserting(false);
  };

  return (
    <div>
      <h1 className="mb-6 text-2xl font-bold text-black dark:text-zinc-50">
        Table Editor
      </h1>

      <div className="flex gap-6">
        {/* Table list */}
        <div className="w-48 shrink-0">
          <h2 className="mb-3 text-sm font-semibold text-zinc-600 dark:text-zinc-400">
            Tables
          </h2>
          {loading && tables.length === 0 ? (
            <p className="text-xs text-zinc-500">Loading...</p>
          ) : tables.length === 0 ? (
            <p className="text-xs text-zinc-500">No tables found</p>
          ) : (
            <div className="space-y-1">
              {tables.map((table) => (
                <button
                  key={table}
                  onClick={() => fetchRows(table)}
                  className={`w-full rounded px-3 py-2 text-left text-sm transition-colors ${
                    selectedTable === table
                      ? "bg-zinc-100 font-medium text-black dark:bg-zinc-800 dark:text-zinc-50"
                      : "text-zinc-600 hover:bg-zinc-50 dark:text-zinc-400 dark:hover:bg-zinc-900"
                  }`}
                >
                  {table}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Table content */}
        <div className="flex-1">
          {selectedTable ? (
            <div>
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-lg font-semibold text-black dark:text-zinc-50">
                  {selectedTable}
                </h2>
                <Button
                  size="sm"
                  onClick={() => setShowInsert(!showInsert)}
                >
                  {showInsert ? "Cancel" : "Insert Row"}
                </Button>
              </div>

              {showInsert && (
                <div className="mb-4 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
                  <form onSubmit={handleInsert} className="space-y-3">
                    {columns
                      .filter((col) => col !== "id" && col !== "created_at" && col !== "updated_at")
                      .map((col) => (
                        <div key={col} className="space-y-1">
                          <Label htmlFor={col} className="text-xs">
                            {col}
                          </Label>
                          <Input
                            id={col}
                            placeholder={col}
                            value={insertData[col] || ""}
                            onChange={(e) =>
                              setInsertData({
                                ...insertData,
                                [col]: e.target.value,
                              })
                            }
                          />
                        </div>
                      ))}
                    {error && (
                      <p className="text-sm text-red-600 dark:text-red-400">
                        {error}
                      </p>
                    )}
                    <Button type="submit" size="sm" disabled={inserting}>
                      {inserting ? "Inserting..." : "Insert"}
                    </Button>
                  </form>
                </div>
              )}

              {loading ? (
                <p className="text-zinc-600 dark:text-zinc-400">Loading...</p>
              ) : rows.length === 0 ? (
                <div className="rounded-lg border border-dashed border-zinc-300 p-8 text-center dark:border-zinc-700">
                  <p className="text-zinc-600 dark:text-zinc-400">
                    No rows in this table. Insert your first row above.
                  </p>
                </div>
              ) : (
                <div className="overflow-x-auto rounded-lg border border-zinc-200 dark:border-zinc-800">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900">
                        {columns.map((col) => (
                          <th
                            key={col}
                            className="px-4 py-3 text-left font-medium text-zinc-600 dark:text-zinc-400"
                          >
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row, i) => (
                        <tr
                          key={i}
                          className="border-b border-zinc-100 dark:border-zinc-800"
                        >
                          {columns.map((col) => (
                            <td
                              key={col}
                              className="px-4 py-3 text-zinc-900 dark:text-zinc-100"
                            >
                              {row[col] === null
                                ? "null"
                                : String(row[col])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
              <p className="text-zinc-600 dark:text-zinc-400">
                Select a table from the sidebar to view its data.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
