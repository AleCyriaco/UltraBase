-- UltraBase — Database Initialization
-- Runs on first container startup via docker-entrypoint-initdb.d

-- Create extensions schema (may not exist in user-created DB)
CREATE SCHEMA IF NOT EXISTS extensions;
GRANT USAGE ON SCHEMA extensions TO PUBLIC;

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

-- =============================================================================
-- Agent tables
-- =============================================================================

-- Agent definitions
CREATE TABLE IF NOT EXISTS public.agent_definitions (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    system_prompt TEXT NOT NULL DEFAULT 'You are a helpful assistant.',
    model TEXT NOT NULL DEFAULT 'gpt-4o-mini',
    config JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Agent sessions (conversation threads)
CREATE TABLE IF NOT EXISTS public.agent_sessions (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    agent_id UUID NOT NULL REFERENCES public.agent_definitions(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    title TEXT DEFAULT 'New conversation',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Agent messages
CREATE TABLE IF NOT EXISTS public.agent_messages (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES public.agent_sessions(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Agent runs (execution logs)
CREATE TABLE IF NOT EXISTS public.agent_runs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    agent_id UUID NOT NULL REFERENCES public.agent_definitions(id) ON DELETE CASCADE,
    session_id UUID NOT NULL REFERENCES public.agent_sessions(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'error')),
    error_message TEXT,
    input TEXT,
    output TEXT,
    metadata JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_agent_definitions_project_id ON public.agent_definitions(project_id);
CREATE INDEX IF NOT EXISTS idx_agent_sessions_agent_id ON public.agent_sessions(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_sessions_project_id ON public.agent_sessions(project_id);
CREATE INDEX IF NOT EXISTS idx_agent_messages_session_id ON public.agent_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_agent_messages_project_id ON public.agent_messages(project_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_agent_id ON public.agent_runs(agent_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_session_id ON public.agent_runs(session_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_project_id ON public.agent_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_status ON public.agent_runs(status);

-- Enable RLS
ALTER TABLE public.agent_definitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;

-- RLS Policies — agent_definitions
CREATE POLICY "Users can view agents in their projects"
    ON public.agent_definitions FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_definitions.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can create agents in their projects"
    ON public.agent_definitions FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_definitions.project_id
            AND pm.user_id = auth.uid()
        )
        OR auth.role() = 'service_role'
    );

CREATE POLICY "Users can update agents in their projects"
    ON public.agent_definitions FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_definitions.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can delete agents in their projects"
    ON public.agent_definitions FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_definitions.project_id
            AND pm.user_id = auth.uid()
        )
    );

-- RLS Policies — agent_sessions
CREATE POLICY "Users can view sessions in their projects"
    ON public.agent_sessions FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_sessions.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can create sessions in their projects"
    ON public.agent_sessions FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_sessions.project_id
            AND pm.user_id = auth.uid()
        )
        OR auth.role() = 'service_role'
    );

CREATE POLICY "Users can delete sessions in their projects"
    ON public.agent_sessions FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_sessions.project_id
            AND pm.user_id = auth.uid()
        )
    );

-- RLS Policies — agent_messages
CREATE POLICY "Users can view messages in their projects"
    ON public.agent_messages FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_messages.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Service role can manage messages"
    ON public.agent_messages FOR ALL
    USING (auth.role() = 'service_role');

-- RLS Policies — agent_runs
CREATE POLICY "Users can view runs in their projects"
    ON public.agent_runs FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = agent_runs.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Service role can manage runs"
    ON public.agent_runs FOR ALL
    USING (auth.role() = 'service_role');

-- Triggers
CREATE TRIGGER agent_definitions_updated_at
    BEFORE UPDATE ON public.agent_definitions
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();

CREATE TRIGGER agent_sessions_updated_at
    BEFORE UPDATE ON public.agent_sessions
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();

-- =============================================================================
-- Workflow tables
-- =============================================================================

-- Workflow definitions
CREATE TABLE IF NOT EXISTS public.workflow_definitions (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    graph JSONB NOT NULL DEFAULT '{"nodes": [], "edges": []}',
    slug TEXT,
    is_deployed BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(project_id, slug)
);

-- Workflow runs
CREATE TABLE IF NOT EXISTS public.workflow_runs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    workflow_id UUID NOT NULL REFERENCES public.workflow_definitions(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'error')),
    error_message TEXT,
    input JSONB DEFAULT '{}',
    output JSONB DEFAULT '{}',
    metadata JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Workflow node runs (per-node execution log)
CREATE TABLE IF NOT EXISTS public.workflow_node_runs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    run_id UUID NOT NULL REFERENCES public.workflow_runs(id) ON DELETE CASCADE,
    node_id TEXT NOT NULL,
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'error', 'skipped')),
    error_message TEXT,
    input JSONB DEFAULT '{}',
    output JSONB DEFAULT '{}',
    metadata JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_workflow_definitions_project_id ON public.workflow_definitions(project_id);
CREATE INDEX IF NOT EXISTS idx_workflow_definitions_slug ON public.workflow_definitions(slug) WHERE slug IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_workflow_runs_workflow_id ON public.workflow_runs(workflow_id);
CREATE INDEX IF NOT EXISTS idx_workflow_runs_project_id ON public.workflow_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_workflow_node_runs_run_id ON public.workflow_node_runs(run_id);

-- Enable RLS
ALTER TABLE public.workflow_definitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_node_runs ENABLE ROW LEVEL SECURITY;

-- RLS Policies — workflow_definitions
CREATE POLICY "Users can view workflows in their projects"
    ON public.workflow_definitions FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = workflow_definitions.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can create workflows in their projects"
    ON public.workflow_definitions FOR INSERT
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = workflow_definitions.project_id
            AND pm.user_id = auth.uid()
        )
        OR auth.role() = 'service_role'
    );

CREATE POLICY "Users can update workflows in their projects"
    ON public.workflow_definitions FOR UPDATE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = workflow_definitions.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can delete workflows in their projects"
    ON public.workflow_definitions FOR DELETE
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = workflow_definitions.project_id
            AND pm.user_id = auth.uid()
        )
    );

-- RLS Policies — workflow_runs
CREATE POLICY "Users can view workflow runs in their projects"
    ON public.workflow_runs FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = workflow_runs.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Service role can manage workflow runs"
    ON public.workflow_runs FOR ALL
    USING (auth.role() = 'service_role');

-- RLS Policies — workflow_node_runs
CREATE POLICY "Users can view node runs in their projects"
    ON public.workflow_node_runs FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.project_members pm
            WHERE pm.project_id = workflow_node_runs.project_id
            AND pm.user_id = auth.uid()
        )
    );

CREATE POLICY "Service role can manage node runs"
    ON public.workflow_node_runs FOR ALL
    USING (auth.role() = 'service_role');

-- Triggers
CREATE TRIGGER workflow_definitions_updated_at
    BEFORE UPDATE ON public.workflow_definitions
    FOR EACH ROW EXECUTE FUNCTION public.update_updated_at();
