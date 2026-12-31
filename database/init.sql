--
-- PostgreSQL database dump
--

\restrict 76KatXtbeTglEceFsxhRKxDxXHDisO4b5B42Sn11w10gpiknujAQuRfAG4TYe5M

-- Dumped from database version 19.0
-- Dumped by pg_dump version 19.0

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: vector; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;


--
-- Name: EXTENSION vector; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: approved_ticket_resolutions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.approved_ticket_resolutions (
    id bigint NOT NULL,
    resolution_id bigint NOT NULL,
    source_ticket_id character varying(100) NOT NULL,
    searchable_text text NOT NULL,
    embedding public.vector(384) NOT NULL,
    approved_by bigint NOT NULL,
    approved_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: approved_ticket_resolutions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.approved_ticket_resolutions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: approved_ticket_resolutions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.approved_ticket_resolutions_id_seq OWNED BY public.approved_ticket_resolutions.id;


--
-- Name: classification_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.classification_categories (
    id bigint NOT NULL,
    name character varying(100) NOT NULL,
    description text NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT classification_categories_description_not_blank CHECK ((btrim(description) <> ''::text)),
    CONSTRAINT classification_categories_name_not_blank CHECK ((btrim((name)::text) <> ''::text))
);


--
-- Name: classification_categories_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.classification_categories_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: classification_categories_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.classification_categories_id_seq OWNED BY public.classification_categories.id;


--
-- Name: classification_confirmations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.classification_confirmations (
    id bigint NOT NULL,
    ticket_description text NOT NULL,
    bart_primary_category character varying(100),
    gemini_primary_category character varying(100),
    gemini_secondary_categories jsonb DEFAULT '[]'::jsonb CONSTRAINT classification_confirmation_gemini_secondary_categorie_not_null NOT NULL,
    identified_issues jsonb DEFAULT '[]'::jsonb NOT NULL,
    confirmed_primary_category character varying(100) CONSTRAINT classification_confirmation_confirmed_primary_category_not_null NOT NULL,
    confirmed_secondary_categories jsonb DEFAULT '[]'::jsonb CONSTRAINT classification_confirmation_confirmed_secondary_catego_not_null NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


--
-- Name: classification_confirmations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.classification_confirmations_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: classification_confirmations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.classification_confirmations_id_seq OWNED BY public.classification_confirmations.id;


--
-- Name: knowledge_base; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.knowledge_base (
    id bigint NOT NULL,
    issue_id text NOT NULL,
    issue_title text NOT NULL,
    category text NOT NULL,
    application text NOT NULL,
    query_text text NOT NULL,
    query_type text NOT NULL,
    symptoms text NOT NULL,
    possible_causes text NOT NULL,
    diagnostic_steps text NOT NULL,
    resolution_steps text NOT NULL,
    escalation_conditions text NOT NULL,
    verification_status text NOT NULL,
    embedding public.vector(384) NOT NULL
);


--
-- Name: knowledge_base_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.knowledge_base_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: knowledge_base_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.knowledge_base_id_seq OWNED BY public.knowledge_base.id;


--
-- Name: recommendation_feedback; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.recommendation_feedback (
    id bigint NOT NULL,
    issue_id character varying(20) NOT NULL,
    ticket_description text NOT NULL,
    decision character varying(10) NOT NULL,
    similarity_score double precision NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    ticket_id character varying(50),
    rejection_reason text,
    acted_by bigint,
    CONSTRAINT recommendation_feedback_decision_check CHECK (((decision)::text = ANY ((ARRAY['accepted'::character varying, 'rejected'::character varying])::text[]))),
    CONSTRAINT recommendation_feedback_similarity_score_check CHECK (((similarity_score >= (0)::double precision) AND (similarity_score <= (1)::double precision)))
);


--
-- Name: recommendation_feedback_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.recommendation_feedback_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: recommendation_feedback_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.recommendation_feedback_id_seq OWNED BY public.recommendation_feedback.id;


--
-- Name: resolved_ticket_knowledge; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.resolved_ticket_knowledge (
    id bigint NOT NULL,
    resolution_id bigint NOT NULL,
    searchable_text text NOT NULL,
    embedding public.vector(384),
    approval_status character varying(20) DEFAULT 'pending'::character varying NOT NULL,
    reviewed_by bigint,
    reviewed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    review_notes text,
    CONSTRAINT resolved_ticket_knowledge_approval_status_check CHECK (((approval_status)::text = ANY ((ARRAY['pending'::character varying, 'approved'::character varying, 'rejected'::character varying])::text[]))),
    CONSTRAINT resolved_ticket_knowledge_check CHECK (((((approval_status)::text = 'pending'::text) AND (reviewed_by IS NULL) AND (reviewed_at IS NULL)) OR (((approval_status)::text <> 'pending'::text) AND (reviewed_by IS NOT NULL) AND (reviewed_at IS NOT NULL))))
);


--
-- Name: resolved_ticket_knowledge_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.resolved_ticket_knowledge ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.resolved_ticket_knowledge_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: schema_audit_snapshots; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.schema_audit_snapshots (
    snapshot_id bigint NOT NULL,
    database_name text NOT NULL,
    schema_name text DEFAULT 'public'::text NOT NULL,
    captured_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    schema_metadata jsonb NOT NULL
);


--
-- Name: schema_audit_snapshots_snapshot_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.schema_audit_snapshots ALTER COLUMN snapshot_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.schema_audit_snapshots_snapshot_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: submitted_tickets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.submitted_tickets (
    id bigint NOT NULL,
    ticket_id character varying(50) NOT NULL,
    ticket_description text NOT NULL,
    analysis_status character varying(40) DEFAULT 'analyzed'::character varying NOT NULL,
    bart_primary_category character varying(100),
    bart_category_score double precision,
    gemini_primary_category character varying(100),
    gemini_secondary_categories jsonb DEFAULT '[]'::jsonb NOT NULL,
    confirmed_primary_category character varying(100),
    confirmed_secondary_categories jsonb DEFAULT '[]'::jsonb NOT NULL,
    classification_status character varying(40) DEFAULT 'pending'::character varying NOT NULL,
    priority character varying(30),
    priority_signals jsonb,
    confirmed_priority_signals jsonb,
    priority_status character varying(30) DEFAULT 'pending'::character varying NOT NULL,
    sentiment character varying(30),
    sentiment_score double precision,
    sentiment_breakdown jsonb DEFAULT '[]'::jsonb NOT NULL,
    ticket_summary text,
    team_recommendation jsonb,
    confirmation_id bigint,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    ticket_title text,
    customer_name character varying(150),
    customer_email character varying(255),
    ticket_status character varying(30) DEFAULT 'Open'::character varying NOT NULL,
    similar_tickets jsonb DEFAULT '[]'::jsonb NOT NULL,
    accepted_resolutions jsonb DEFAULT '[]'::jsonb NOT NULL,
    submission_source character varying(20) DEFAULT 'manual'::character varying NOT NULL,
    upload_batch_id text,
    source_row_number integer,
    client_id bigint,
    assigned_to bigint,
    client_resolution_confirmed boolean,
    client_resolution_feedback text,
    client_confirmed_at timestamp with time zone,
    CONSTRAINT chk_submitted_ticket_status CHECK (((ticket_status)::text = ANY ((ARRAY['Open'::character varying, 'In Progress'::character varying, 'Resolved'::character varying, 'Closed'::character varying])::text[])))
);


--
-- Name: submitted_tickets_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.submitted_tickets ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.submitted_tickets_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: support_tickets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.support_tickets (
    id bigint NOT NULL,
    ticket_text text NOT NULL,
    ticket_ids jsonb,
    category_labels jsonb,
    ticket_count integer DEFAULT 1,
    language character varying(10),
    embedding public.vector(384) NOT NULL,
    source_dataset character varying(100),
    record_id character varying(100),
    ticket_title text,
    root_cause text,
    resolution_steps jsonb,
    priority character varying(20),
    diagnostic_summary text,
    applications text,
    status character varying(30),
    record_type character varying(30)
);


--
-- Name: support_tickets_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.support_tickets_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: support_tickets_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.support_tickets_id_seq OWNED BY public.support_tickets.id;


--
-- Name: ticket_resolution_feedback; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ticket_resolution_feedback (
    id bigint NOT NULL,
    ticket_id character varying(100) NOT NULL,
    source_issue_id character varying(100) NOT NULL,
    source_ticket_id character varying(100),
    source_resolution_id bigint,
    decision character varying(10) NOT NULL,
    decision_reason text,
    acted_by bigint NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT ticket_resolution_feedback_check CHECK (((source_ticket_id IS NULL) = (source_resolution_id IS NULL))),
    CONSTRAINT ticket_resolution_feedback_decision_check CHECK (((decision)::text = ANY ((ARRAY['accepted'::character varying, 'declined'::character varying])::text[])))
);


--
-- Name: ticket_resolution_feedback_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.ticket_resolution_feedback_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ticket_resolution_feedback_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.ticket_resolution_feedback_id_seq OWNED BY public.ticket_resolution_feedback.id;


--
-- Name: ticket_resolutions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ticket_resolutions (
    id bigint NOT NULL,
    ticket_id character varying(50) NOT NULL,
    attempt_number integer NOT NULL,
    root_cause text NOT NULL,
    resolution_steps text NOT NULL,
    verification_notes text,
    resolution_status character varying(20) DEFAULT 'attempted'::character varying NOT NULL,
    created_by bigint NOT NULL,
    verified_by bigint,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    verified_at timestamp with time zone,
    is_current boolean DEFAULT false NOT NULL,
    CONSTRAINT ticket_resolutions_attempt_number_check CHECK ((attempt_number > 0)),
    CONSTRAINT ticket_resolutions_check CHECK (((((resolution_status)::text = 'verified'::text) AND (verified_by IS NOT NULL) AND (verified_at IS NOT NULL)) OR (((resolution_status)::text <> 'verified'::text) AND (verified_by IS NULL) AND (verified_at IS NULL)))),
    CONSTRAINT ticket_resolutions_current_must_be_verified CHECK (((is_current = false) OR ((resolution_status)::text = 'verified'::text))),
    CONSTRAINT ticket_resolutions_resolution_status_check CHECK (((resolution_status)::text = ANY ((ARRAY['attempted'::character varying, 'unsuccessful'::character varying, 'verified'::character varying])::text[])))
);


--
-- Name: ticket_resolutions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.ticket_resolutions ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.ticket_resolutions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: upload_batches; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.upload_batches (
    batch_id text NOT NULL,
    original_filename text NOT NULL,
    total_rows integer DEFAULT 0 NOT NULL,
    successful_rows integer DEFAULT 0 NOT NULL,
    failed_rows integer DEFAULT 0 NOT NULL,
    skipped_rows integer DEFAULT 0 NOT NULL,
    batch_status character varying(30) DEFAULT 'processing'::character varying NOT NULL,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone,
    uploaded_by bigint
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id bigint NOT NULL,
    name character varying(150) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash text NOT NULL,
    role character varying(20) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT users_role_check CHECK (((role)::text = ANY ((ARRAY['supervisor'::character varying, 'support_team'::character varying, 'client'::character varying])::text[])))
);


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.users ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: approved_ticket_resolutions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approved_ticket_resolutions ALTER COLUMN id SET DEFAULT nextval('public.approved_ticket_resolutions_id_seq'::regclass);


--
-- Name: classification_categories id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classification_categories ALTER COLUMN id SET DEFAULT nextval('public.classification_categories_id_seq'::regclass);


--
-- Name: classification_confirmations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classification_confirmations ALTER COLUMN id SET DEFAULT nextval('public.classification_confirmations_id_seq'::regclass);


--
-- Name: knowledge_base id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_base ALTER COLUMN id SET DEFAULT nextval('public.knowledge_base_id_seq'::regclass);


--
-- Name: recommendation_feedback id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recommendation_feedback ALTER COLUMN id SET DEFAULT nextval('public.recommendation_feedback_id_seq'::regclass);


--
-- Name: support_tickets id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.support_tickets ALTER COLUMN id SET DEFAULT nextval('public.support_tickets_id_seq'::regclass);


--
-- Name: ticket_resolution_feedback id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback ALTER COLUMN id SET DEFAULT nextval('public.ticket_resolution_feedback_id_seq'::regclass);


--
-- Name: approved_ticket_resolutions approved_ticket_resolutions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approved_ticket_resolutions
    ADD CONSTRAINT approved_ticket_resolutions_pkey PRIMARY KEY (id);


--
-- Name: approved_ticket_resolutions approved_ticket_resolutions_resolution_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approved_ticket_resolutions
    ADD CONSTRAINT approved_ticket_resolutions_resolution_id_key UNIQUE (resolution_id);


--
-- Name: classification_categories classification_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classification_categories
    ADD CONSTRAINT classification_categories_pkey PRIMARY KEY (id);


--
-- Name: classification_confirmations classification_confirmations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.classification_confirmations
    ADD CONSTRAINT classification_confirmations_pkey PRIMARY KEY (id);


--
-- Name: knowledge_base knowledge_base_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_base
    ADD CONSTRAINT knowledge_base_pkey PRIMARY KEY (id);


--
-- Name: knowledge_base knowledge_base_query_text_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.knowledge_base
    ADD CONSTRAINT knowledge_base_query_text_key UNIQUE (query_text);


--
-- Name: recommendation_feedback recommendation_feedback_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recommendation_feedback
    ADD CONSTRAINT recommendation_feedback_pkey PRIMARY KEY (id);


--
-- Name: resolved_ticket_knowledge resolved_ticket_knowledge_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resolved_ticket_knowledge
    ADD CONSTRAINT resolved_ticket_knowledge_pkey PRIMARY KEY (id);


--
-- Name: resolved_ticket_knowledge resolved_ticket_knowledge_resolution_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resolved_ticket_knowledge
    ADD CONSTRAINT resolved_ticket_knowledge_resolution_id_key UNIQUE (resolution_id);


--
-- Name: schema_audit_snapshots schema_audit_snapshots_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.schema_audit_snapshots
    ADD CONSTRAINT schema_audit_snapshots_pkey PRIMARY KEY (snapshot_id);


--
-- Name: submitted_tickets submitted_tickets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submitted_tickets
    ADD CONSTRAINT submitted_tickets_pkey PRIMARY KEY (id);


--
-- Name: submitted_tickets submitted_tickets_ticket_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submitted_tickets
    ADD CONSTRAINT submitted_tickets_ticket_id_key UNIQUE (ticket_id);


--
-- Name: support_tickets support_tickets_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.support_tickets
    ADD CONSTRAINT support_tickets_pkey PRIMARY KEY (id);


--
-- Name: ticket_resolution_feedback ticket_resolution_feedback_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback
    ADD CONSTRAINT ticket_resolution_feedback_pkey PRIMARY KEY (id);


--
-- Name: ticket_resolution_feedback ticket_resolution_feedback_ticket_id_source_issue_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback
    ADD CONSTRAINT ticket_resolution_feedback_ticket_id_source_issue_id_key UNIQUE (ticket_id, source_issue_id);


--
-- Name: ticket_resolutions ticket_resolutions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_pkey PRIMARY KEY (id);


--
-- Name: ticket_resolutions ticket_resolutions_ticket_id_attempt_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_ticket_id_attempt_number_key UNIQUE (ticket_id, attempt_number);


--
-- Name: upload_batches upload_batches_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.upload_batches
    ADD CONSTRAINT upload_batches_pkey PRIMARY KEY (batch_id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: idx_approved_ticket_resolutions_source_ticket; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_approved_ticket_resolutions_source_ticket ON public.approved_ticket_resolutions USING btree (source_ticket_id);


--
-- Name: idx_classification_confirmations_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_classification_confirmations_created_at ON public.classification_confirmations USING btree (created_at);


--
-- Name: idx_one_current_verified_resolution_per_ticket; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX idx_one_current_verified_resolution_per_ticket ON public.ticket_resolutions USING btree (ticket_id) WHERE (is_current = true);


--
-- Name: idx_recommendation_feedback_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_recommendation_feedback_created_at ON public.recommendation_feedback USING btree (created_at);


--
-- Name: idx_recommendation_feedback_issue_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_recommendation_feedback_issue_id ON public.recommendation_feedback USING btree (issue_id);


--
-- Name: idx_submitted_tickets_batch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_submitted_tickets_batch ON public.submitted_tickets USING btree (upload_batch_id);


--
-- Name: idx_submitted_tickets_source; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_submitted_tickets_source ON public.submitted_tickets USING btree (submission_source);


--
-- Name: idx_ticket_resolution_feedback_source; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ticket_resolution_feedback_source ON public.ticket_resolution_feedback USING btree (source_ticket_id);


--
-- Name: idx_ticket_resolution_feedback_ticket; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ticket_resolution_feedback_ticket ON public.ticket_resolution_feedback USING btree (ticket_id);


--
-- Name: idx_upload_batches_uploaded_by; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_upload_batches_uploaded_by ON public.upload_batches USING btree (uploaded_by);


--
-- Name: uq_classification_categories_name_ci; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_classification_categories_name_ci ON public.classification_categories USING btree (lower((name)::text));


--
-- Name: approved_ticket_resolutions approved_ticket_resolutions_approved_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approved_ticket_resolutions
    ADD CONSTRAINT approved_ticket_resolutions_approved_by_fkey FOREIGN KEY (approved_by) REFERENCES public.users(id);


--
-- Name: approved_ticket_resolutions approved_ticket_resolutions_resolution_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approved_ticket_resolutions
    ADD CONSTRAINT approved_ticket_resolutions_resolution_id_fkey FOREIGN KEY (resolution_id) REFERENCES public.ticket_resolutions(id) ON DELETE RESTRICT;


--
-- Name: approved_ticket_resolutions approved_ticket_resolutions_source_ticket_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.approved_ticket_resolutions
    ADD CONSTRAINT approved_ticket_resolutions_source_ticket_id_fkey FOREIGN KEY (source_ticket_id) REFERENCES public.submitted_tickets(ticket_id) ON DELETE RESTRICT;


--
-- Name: recommendation_feedback recommendation_feedback_acted_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recommendation_feedback
    ADD CONSTRAINT recommendation_feedback_acted_by_fkey FOREIGN KEY (acted_by) REFERENCES public.users(id);


--
-- Name: recommendation_feedback recommendation_feedback_ticket_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.recommendation_feedback
    ADD CONSTRAINT recommendation_feedback_ticket_id_fkey FOREIGN KEY (ticket_id) REFERENCES public.submitted_tickets(ticket_id);


--
-- Name: resolved_ticket_knowledge resolved_ticket_knowledge_resolution_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resolved_ticket_knowledge
    ADD CONSTRAINT resolved_ticket_knowledge_resolution_id_fkey FOREIGN KEY (resolution_id) REFERENCES public.ticket_resolutions(id);


--
-- Name: resolved_ticket_knowledge resolved_ticket_knowledge_reviewed_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resolved_ticket_knowledge
    ADD CONSTRAINT resolved_ticket_knowledge_reviewed_by_fkey FOREIGN KEY (reviewed_by) REFERENCES public.users(id);


--
-- Name: submitted_tickets submitted_tickets_assigned_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submitted_tickets
    ADD CONSTRAINT submitted_tickets_assigned_to_fkey FOREIGN KEY (assigned_to) REFERENCES public.users(id);


--
-- Name: submitted_tickets submitted_tickets_client_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submitted_tickets
    ADD CONSTRAINT submitted_tickets_client_id_fkey FOREIGN KEY (client_id) REFERENCES public.users(id);


--
-- Name: submitted_tickets submitted_tickets_confirmation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submitted_tickets
    ADD CONSTRAINT submitted_tickets_confirmation_id_fkey FOREIGN KEY (confirmation_id) REFERENCES public.classification_confirmations(id);


--
-- Name: submitted_tickets submitted_tickets_upload_batch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submitted_tickets
    ADD CONSTRAINT submitted_tickets_upload_batch_id_fkey FOREIGN KEY (upload_batch_id) REFERENCES public.upload_batches(batch_id);


--
-- Name: ticket_resolution_feedback ticket_resolution_feedback_acted_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback
    ADD CONSTRAINT ticket_resolution_feedback_acted_by_fkey FOREIGN KEY (acted_by) REFERENCES public.users(id);


--
-- Name: ticket_resolution_feedback ticket_resolution_feedback_source_resolution_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback
    ADD CONSTRAINT ticket_resolution_feedback_source_resolution_id_fkey FOREIGN KEY (source_resolution_id) REFERENCES public.ticket_resolutions(id) ON DELETE RESTRICT;


--
-- Name: ticket_resolution_feedback ticket_resolution_feedback_source_ticket_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback
    ADD CONSTRAINT ticket_resolution_feedback_source_ticket_id_fkey FOREIGN KEY (source_ticket_id) REFERENCES public.submitted_tickets(ticket_id) ON DELETE RESTRICT;


--
-- Name: ticket_resolution_feedback ticket_resolution_feedback_ticket_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolution_feedback
    ADD CONSTRAINT ticket_resolution_feedback_ticket_id_fkey FOREIGN KEY (ticket_id) REFERENCES public.submitted_tickets(ticket_id) ON DELETE CASCADE;


--
-- Name: ticket_resolutions ticket_resolutions_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: ticket_resolutions ticket_resolutions_ticket_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_ticket_id_fkey FOREIGN KEY (ticket_id) REFERENCES public.submitted_tickets(ticket_id);


--
-- Name: ticket_resolutions ticket_resolutions_verified_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_resolutions
    ADD CONSTRAINT ticket_resolutions_verified_by_fkey FOREIGN KEY (verified_by) REFERENCES public.users(id);


--
-- Name: upload_batches upload_batches_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.upload_batches
    ADD CONSTRAINT upload_batches_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: approved_ticket_resolution_chunks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.approved_ticket_resolution_chunks (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    approved_resolution_id bigint NOT NULL
        REFERENCES public.approved_ticket_resolutions(id) ON DELETE CASCADE,
    chunk_index integer NOT NULL CHECK (chunk_index >= 0),
    chunk_text text NOT NULL CHECK (btrim(chunk_text) <> ''),
    embedding public.vector(384) NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT uq_approved_resolution_chunk_order
        UNIQUE (approved_resolution_id, chunk_index)
);

CREATE INDEX idx_approved_resolution_chunks_embedding
    ON public.approved_ticket_resolution_chunks
    USING hnsw (embedding public.vector_cosine_ops);

CREATE INDEX idx_approved_resolution_chunks_parent_order
    ON public.approved_ticket_resolution_chunks (approved_resolution_id, chunk_index);

INSERT INTO public.approved_ticket_resolution_chunks (
    approved_resolution_id, chunk_index, chunk_text, embedding
)
SELECT id, 0, searchable_text, embedding
FROM public.approved_ticket_resolutions
ON CONFLICT (approved_resolution_id, chunk_index) DO NOTHING;


--
-- PostgreSQL database dump complete
--

\unrestrict 76KatXtbeTglEceFsxhRKxDxXHDisO4b5B42Sn11w10gpiknujAQuRfAG4TYe5M
