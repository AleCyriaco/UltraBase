-- UltraBase — Database Initialization
-- Runs on first container startup via docker-entrypoint-initdb.d

-- Enable extensions
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions;

-- Auth schema (required by GoTrue)
CREATE SCHEMA IF NOT EXISTS auth;

-- Storage schema
CREATE SCHEMA IF NOT EXISTS storage;

-- Create roles required by Supabase stack
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'anon') THEN
        CREATE ROLE anon NOLOGIN NOINHERIT;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'authenticated') THEN
        CREATE ROLE authenticated NOLOGIN NOINHERIT;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'service_role') THEN
        CREATE ROLE service_role NOLOGIN NOINHERIT BYPASSRLS;
    END IF;
END
$$;

-- Grant usage on schemas to roles
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT ALL ON SCHEMA public TO service_role;
GRANT USAGE ON SCHEMA storage TO anon, authenticated, service_role;
GRANT ALL ON SCHEMA storage TO service_role;

-- Default privileges for future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO anon;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA storage GRANT SELECT ON TABLES TO anon;
ALTER DEFAULT PRIVILEGES IN SCHEMA storage GRANT ALL ON TABLES TO authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA storage GRANT ALL ON TABLES TO service_role;

-- =============================================================================
-- UltraBase core tables
-- =============================================================================

-- Organizations
CREATE TABLE IF NOT EXISTS public.organizations (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    name TEXT NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Projects
CREATE TABLE IF NOT EXISTS public.projects (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(org_id, slug)
);

-- Project members
CREATE TABLE IF NOT EXISTS public.project_members (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'member')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(project_id, user_id)
);

-- Enable RLS
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.project_members ENABLE ROW LEVEL SECURITY;

-- =============================================================================
-- RLS Policies — organizations
-- =============================================================================

-- SELECT: users can view orgs where they are a member
CREATE POLICY "Users can view their organizations"
    ON public.organizations FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            JOIN public.projects p ON p.id = pm.project_id
            WHERE p.org_id = organizations.id
            AND pm.user_id = auth.uid()
        )
    );

-- INSERT: authenticated users can create orgs
CREATE POLICY "Authenticated users can create organizations"
    ON public.organizations FOR INSERT
    WITH CHECK (auth.role() = 'authenticated');

-- UPDATE: org members with owner/admin role can update
CREATE POLICY "Org admins can update organizations"
    ON public.organizations FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            JOIN public.projects p ON p.id = pm.project_id
            WHERE p.org_id = organizations.id
            AND pm.user_id = auth.uid()
            AND pm.role IN ('owner', 'admin')
        )
    );

-- DELETE: org owners can delete
CREATE POLICY "Org owners can delete organizations"
    ON public.organizations FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            JOIN public.projects p ON p.id = pm.project_id
            WHERE p.org_id = organizations.id
            AND pm.user_id = auth.uid()
            AND pm.role = 'owner'
        )
    );

-- =============================================================================
-- RLS Policies — projects
-- =============================================================================

-- SELECT: users can view their projects
CREATE POLICY "Users can view their projects"
    ON public.projects FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = projects.id
            AND pm.user_id = auth.uid()
        )
    );

-- INSERT: org members can create projects in their org
CREATE POLICY "Org members can create projects"
    ON public.projects FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            JOIN public.projects p ON p.id = pm.project_id
            WHERE p.org_id = projects.org_id
            AND pm.user_id = auth.uid()
        )
        OR auth.role() = 'service_role'
    );

-- UPDATE: project admins/owners can update
CREATE POLICY "Project admins can update projects"
    ON public.projects FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = projects.id
            AND pm.user_id = auth.uid()
            AND pm.role IN ('owner', 'admin')
        )
    );

-- DELETE: project owners can delete
CREATE POLICY "Project owners can delete projects"
    ON public.projects FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = projects.id
            AND pm.user_id = auth.uid()
            AND pm.role = 'owner'
        )
    );

-- =============================================================================
-- RLS Policies — project_members
-- =============================================================================

-- SELECT: users can view members of their projects
CREATE POLICY "Users can view members of their projects"
    ON public.project_members FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = project_members.project_id
            AND pm.user_id = auth.uid()
        )
    );

-- INSERT: project admins can add members
CREATE POLICY "Project admins can add members"
    ON public.project_members FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = project_members.project_id
            AND pm.user_id = auth.uid()
            AND pm.role IN ('owner', 'admin')
        )
        OR auth.role() = 'service_role'
    );

-- UPDATE: project admins can update member roles
CREATE POLICY "Project admins can update members"
    ON public.project_members FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = project_members.project_id
            AND pm.user_id = auth.uid()
            AND pm.role IN ('owner', 'admin')
        )
    );

-- DELETE: project admins can remove members
CREATE POLICY "Project admins can remove members"
    ON public.project_members FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = project_members.project_id
            AND pm.user_id = auth.uid()
            AND pm.role IN ('owner', 'admin')
        )
    );

-- =============================================================================
-- Storage tables (simple file storage)
-- =============================================================================

-- Storage buckets
CREATE TABLE IF NOT EXISTS storage.buckets (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    name TEXT UNIQUE NOT NULL,
    public BOOLEAN NOT NULL DEFAULT false,
    file_size_limit BIGINT,  -- bytes, null = unlimited
    allowed_mime_types TEXT[], -- null = allow all
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Storage objects (files)
CREATE TABLE IF NOT EXISTS storage.objects (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    bucket_id UUID NOT NULL REFERENCES storage.buckets(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    owner UUID, -- user who uploaded
    size BIGINT NOT NULL DEFAULT 0,
    mime_type TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(bucket_id, name)
);

-- Enable RLS on storage
ALTER TABLE storage.buckets ENABLE ROW LEVEL SECURITY;
ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;

-- RLS Policies — buckets
CREATE POLICY "Anyone can view public buckets"
    ON storage.buckets FOR SELECT
    USING (public = true OR auth.role() = 'service_role');

CREATE POLICY "Authenticated users can view buckets"
    ON storage.buckets FOR SELECT
    USING (auth.role() = 'authenticated');

CREATE POLICY "Service role can manage buckets"
    ON storage.buckets FOR ALL
    USING (auth.role() = 'service_role');

-- RLS Policies — objects
CREATE POLICY "Anyone can view objects in public buckets"
    ON storage.objects FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM storage.buckets b
            WHERE b.id = objects.bucket_id
            AND b.public = true
        )
        OR auth.role() = 'service_role'
    );

CREATE POLICY "Authenticated users can view objects"
    ON storage.objects FOR SELECT
    USING (auth.role() = 'authenticated');

CREATE POLICY "Authenticated users can upload objects"
    ON storage.objects FOR INSERT
    WITH CHECK (auth.role() = 'authenticated');

CREATE POLICY "Owners can update their objects"
    ON storage.objects FOR UPDATE
    USING (owner = auth.uid() OR auth.role() = 'service_role');

CREATE POLICY "Owners can delete their objects"
    ON storage.objects FOR DELETE
    USING (owner = auth.uid() OR auth.role() = 'service_role');

-- Update triggers
CREATE OR REPLACE FUNCTION public.update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER organizations_updated_at
    BEFORE UPDATE ON public.organizations
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();

CREATE TRIGGER projects_updated_at
    BEFORE UPDATE ON public.projects
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();

CREATE TRIGGER buckets_updated_at
    BEFORE UPDATE ON storage.buckets
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();

CREATE TRIGGER objects_updated_at
    BEFORE UPDATE ON storage.objects
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();

-- Create a default storage bucket
INSERT INTO storage.buckets (name, public) VALUES ('default', true) ON CONFLICT DO NOTHING;

-- =============================================================================
-- RAG tables
-- =============================================================================

-- Sources (uploaded documents)
CREATE TABLE IF NOT EXISTS public.rag_sources (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('pdf', 'docx', 'html', 'url', 'text')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'ready', 'error')),
    error_message TEXT,
    original_text TEXT,
    extracted_text TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Chunks (text chunks with embeddings)
CREATE TABLE IF NOT EXISTS public.rag_chunks (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    source_id UUID NOT NULL REFERENCES public.rag_sources(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    embedding extensions.vector(1536),
    token_count INTEGER,
    chunk_index INTEGER NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_rag_sources_project_id ON public.rag_sources(project_id);
CREATE INDEX IF NOT EXISTS idx_rag_sources_status ON public.rag_sources(status);
CREATE INDEX IF NOT EXISTS idx_rag_chunks_source_id ON public.rag_chunks(source_id);
CREATE INDEX IF NOT EXISTS idx_rag_chunks_project_id ON public.rag_chunks(project_id);

-- HNSW index for vector similarity search (cosine distance)
CREATE INDEX IF NOT EXISTS idx_rag_chunks_embedding ON public.rag_chunks
    USING hnsw (embedding extensions.vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- GIN index for full-text search
ALTER TABLE public.rag_chunks ADD COLUMN IF NOT EXISTS content_tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;
CREATE INDEX IF NOT EXISTS idx_rag_chunks_content_tsv ON public.rag_chunks USING gin(content_tsv);

-- Enable RLS
ALTER TABLE public.rag_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rag_chunks ENABLE ROW LEVEL SECURITY;

-- RLS Policies — rag_sources
CREATE POLICY "Users can view sources in their projects"
    ON public.rag_sources FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = rag_sources.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can create sources in their projects"
    ON public.rag_sources FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = rag_sources.project_id
            AND pm.user_id = auth.uid()
        )
        OR auth.role() = 'service_role'
    );

CREATE POLICY "Users can update sources in their projects"
    ON public.rag_sources FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = rag_sources.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can delete sources in their projects"
    ON public.rag_sources FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = rag_sources.project_id
            AND pm.user_id = auth.uid()
        )
    );

-- RLS Policies — rag_chunks
CREATE POLICY "Users can view chunks in their projects"
    ON public.rag_chunks FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = rag_chunks.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Service role can manage chunks"
    ON public.rag_chunks FOR ALL
    USING (auth.role() = 'service_role');

-- Triggers
CREATE TRIGGER rag_sources_updated_at
    BEFORE UPDATE ON public.rag_sources
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();
