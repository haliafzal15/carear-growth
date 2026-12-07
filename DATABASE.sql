-- ============================================================
-- CAREERCOACH DATABASE
-- PostgreSQL
-- ============================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;


-- ============================================================
-- 1. USERS
-- ============================================================

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    profile_picture_url TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 1b. PASSWORD RESET TOKENS
-- ============================================================

CREATE TABLE password_reset_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    token_hash TEXT UNIQUE NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 2. STUDENT PROFILE
-- ============================================================

CREATE TABLE student_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID UNIQUE NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    current_university VARCHAR(255),
    degree_program VARCHAR(255),

    semester VARCHAR(50),

    gpa NUMERIC(5,2),
    gpa_scale NUMERIC(5,2) DEFAULT 4.0,

    country VARCHAR(120),
    nationality VARCHAR(120),

    graduation_year INTEGER,

    preferred_degree_level VARCHAR(100),
    preferred_field VARCHAR(255),

    annual_budget_min NUMERIC(14,2),
    annual_budget_max NUMERIC(14,2),

    preferred_countries JSONB DEFAULT '[]'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 3. EDUCATION HISTORY
-- ============================================================

CREATE TABLE education_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    institution_name VARCHAR(255),
    degree_name VARCHAR(255),
    field_of_study VARCHAR(255),

    start_year INTEGER,
    end_year INTEGER,

    gpa NUMERIC(5,2),
    gpa_scale NUMERIC(5,2),

    country VARCHAR(120),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 4. SKILLS
-- ============================================================

CREATE TABLE skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    name VARCHAR(255) UNIQUE NOT NULL,
    category VARCHAR(150),
    description TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 5. USER SKILLS
-- ============================================================

CREATE TABLE user_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    skill_id UUID NOT NULL
        REFERENCES skills(id)
        ON DELETE CASCADE,

    self_rating INTEGER CHECK (self_rating BETWEEN 1 AND 5),

    verified_rating NUMERIC(5,2),

    is_verified BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE(user_id, skill_id)
);


-- ============================================================
-- 6. CERTIFICATES / INTERNSHIPS
-- ============================================================

CREATE TABLE certificates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    title VARCHAR(255) NOT NULL,
    category VARCHAR(100),

    organization VARCHAR(255),
    issue_date DATE,

    file_url TEXT,
    verification_url TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);



-- ============================================================
-- 7. SKILL TESTS
-- ============================================================

CREATE TABLE skill_tests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    skill_id UUID NOT NULL
        REFERENCES skills(id)
        ON DELETE CASCADE,

    difficulty VARCHAR(50),

    generated_by_model VARCHAR(255),

    status VARCHAR(50) NOT NULL DEFAULT 'generated',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 8. SKILL TEST QUESTIONS
-- ============================================================

CREATE TABLE skill_test_questions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    test_id UUID NOT NULL
        REFERENCES skill_tests(id)
        ON DELETE CASCADE,

    question_text TEXT NOT NULL,

    question_type VARCHAR(50) NOT NULL DEFAULT 'multiple_choice',

    options JSONB DEFAULT '[]'::jsonb,

    correct_answer JSONB,

    explanation TEXT,

    points NUMERIC(6,2) DEFAULT 1,

    question_order INTEGER NOT NULL
);


-- ============================================================
-- 9. SKILL TEST ATTEMPTS
-- ============================================================

CREATE TABLE skill_test_attempts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    test_id UUID NOT NULL
        REFERENCES skill_tests(id)
        ON DELETE CASCADE,

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    answers JSONB DEFAULT '{}'::jsonb,

    score NUMERIC(8,2),
    percentage NUMERIC(5,2),

    passed BOOLEAN,

    started_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);


-- ============================================================
-- 10. CAREER PATHS
-- ============================================================

CREATE TABLE career_paths (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    name VARCHAR(255) UNIQUE NOT NULL,
    slug VARCHAR(255) UNIQUE NOT NULL,

    description TEXT,
    category VARCHAR(150),

    required_skills JSONB DEFAULT '[]'::jsonb,
    related_fields JSONB DEFAULT '[]'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 11. CAREER ASSESSMENTS
-- ============================================================

CREATE TABLE career_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    knows_career_path BOOLEAN,

    answers JSONB DEFAULT '{}'::jsonb,

    ai_analysis JSONB DEFAULT '{}'::jsonb,

    completed BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 12. CAREER RECOMMENDATIONS
-- ============================================================

CREATE TABLE career_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    assessment_id UUID NOT NULL
        REFERENCES career_assessments(id)
        ON DELETE CASCADE,

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    career_path_id UUID NOT NULL
        REFERENCES career_paths(id)
        ON DELETE CASCADE,

    match_score NUMERIC(5,2),

    reason TEXT,

    rank_position INTEGER,

    selected BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 13. COUNTRIES
-- ============================================================

CREATE TABLE countries (
    id BIGSERIAL PRIMARY KEY,

    name VARCHAR(150) UNIQUE NOT NULL,

    iso2 CHAR(2),
    iso3 CHAR(3),

    currency VARCHAR(10)
);


-- ============================================================
-- 14. UNIVERSITIES
-- ============================================================

CREATE TABLE universities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    name VARCHAR(500) NOT NULL,
    slug VARCHAR(500) UNIQUE,

    country_id BIGINT
        REFERENCES countries(id)
        ON DELETE SET NULL,

    city VARCHAR(255),
    state VARCHAR(255),

    official_website TEXT,

    logo_url TEXT,

    university_type VARCHAR(100),

    description TEXT,

    latitude NUMERIC(10,7),
    longitude NUMERIC(10,7),

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    data_quality_score NUMERIC(5,2),

    last_verified_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 15. UNIVERSITY RANKINGS
-- ============================================================

CREATE TABLE university_rankings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    university_id UUID NOT NULL
        REFERENCES universities(id)
        ON DELETE CASCADE,

    ranking_provider VARCHAR(255),

    ranking_year INTEGER,

    world_rank INTEGER,

    subject VARCHAR(255),

    source_url TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 16. PROGRAMS
-- ============================================================

CREATE TABLE programs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    university_id UUID NOT NULL
        REFERENCES universities(id)
        ON DELETE CASCADE,

    name VARCHAR(500) NOT NULL,

    normalized_name VARCHAR(500),

    degree_level VARCHAR(100),

    field_of_study VARCHAR(255),

    department VARCHAR(255),
    faculty VARCHAR(255),

    duration_months INTEGER,

    study_mode VARCHAR(100),

    language VARCHAR(100),

    campus VARCHAR(255),

    program_url TEXT,

    application_url TEXT,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    last_verified_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 17. PROGRAM COSTS
-- ============================================================

CREATE TABLE program_costs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    program_id UUID NOT NULL
        REFERENCES programs(id)
        ON DELETE CASCADE,

    academic_year VARCHAR(50),

    student_type VARCHAR(50),

    tuition_amount NUMERIC(14,2),

    currency VARCHAR(10),

    tuition_period VARCHAR(50),

    additional_fees NUMERIC(14,2),

    source_url TEXT,

    last_verified_at TIMESTAMPTZ
);


-- ============================================================
-- 18. PROGRAM REQUIREMENTS
-- ============================================================

CREATE TABLE program_requirements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    program_id UUID NOT NULL
        REFERENCES programs(id)
        ON DELETE CASCADE,

    minimum_gpa NUMERIC(5,2),

    gpa_scale NUMERIC(5,2),

    ielts_required BOOLEAN DEFAULT FALSE,

    ielts_min_score NUMERIC(4,1),

    toefl_required BOOLEAN DEFAULT FALSE,

    toefl_min_score NUMERIC(5,1),

    gre_required BOOLEAN DEFAULT FALSE,

    gmat_required BOOLEAN DEFAULT FALSE,

    work_experience_required BOOLEAN DEFAULT FALSE,

    minimum_work_experience_months INTEGER,

    required_degree VARCHAR(500),

    accepted_fields JSONB DEFAULT '[]'::jsonb,

    other_requirements TEXT,

    source_url TEXT,

    last_verified_at TIMESTAMPTZ
);


-- ============================================================
-- 19. PROGRAM DEADLINES
-- ============================================================

CREATE TABLE program_deadlines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    program_id UUID NOT NULL
        REFERENCES programs(id)
        ON DELETE CASCADE,

    intake VARCHAR(100),

    application_open_date DATE,

    application_deadline DATE,

    international_deadline DATE,

    academic_year VARCHAR(50),

    source_url TEXT,

    last_verified_at TIMESTAMPTZ
);


-- ============================================================
-- 20. SCHOLARSHIPS
-- ============================================================

CREATE TABLE scholarships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    university_id UUID
        REFERENCES universities(id)
        ON DELETE SET NULL,

    name VARCHAR(500) NOT NULL,

    description TEXT,

    provider VARCHAR(255),

    scholarship_type VARCHAR(100),

    amount NUMERIC(14,2),

    currency VARCHAR(10),

    coverage_type VARCHAR(100),

    coverage_description TEXT,

    application_url TEXT,

    automatic_consideration BOOLEAN DEFAULT FALSE,

    international_students BOOLEAN DEFAULT TRUE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    source_url TEXT,

    last_verified_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 21. SCHOLARSHIP REQUIREMENTS
-- ============================================================

CREATE TABLE scholarship_requirements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    scholarship_id UUID NOT NULL
        REFERENCES scholarships(id)
        ON DELETE CASCADE,

    minimum_gpa NUMERIC(5,2),

    gpa_scale NUMERIC(5,2),

    eligible_countries JSONB DEFAULT '[]'::jsonb,

    eligible_degree_levels JSONB DEFAULT '[]'::jsonb,

    eligible_fields JSONB DEFAULT '[]'::jsonb,

    financial_need_required BOOLEAN DEFAULT FALSE,

    minimum_ielts NUMERIC(4,1),

    other_requirements TEXT,

    source_url TEXT
);


-- ============================================================
-- 22. SCHOLARSHIP-PROGRAM RELATIONSHIP
-- ============================================================

CREATE TABLE scholarship_programs (
    scholarship_id UUID NOT NULL
        REFERENCES scholarships(id)
        ON DELETE CASCADE,

    program_id UUID NOT NULL
        REFERENCES programs(id)
        ON DELETE CASCADE,

    PRIMARY KEY (scholarship_id, program_id)
);


-- ============================================================
-- 23. SAVED UNIVERSITIES
-- ============================================================

CREATE TABLE saved_universities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    university_id UUID NOT NULL
        REFERENCES universities(id)
        ON DELETE CASCADE,

    program_id UUID
        REFERENCES programs(id)
        ON DELETE CASCADE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE UNIQUE INDEX uq_saved_university_program
ON saved_universities(user_id, university_id, program_id)
WHERE program_id IS NOT NULL;


CREATE UNIQUE INDEX uq_saved_university_without_program
ON saved_universities(user_id, university_id)
WHERE program_id IS NULL;


-- ============================================================
-- 24. SHORTLISTED SCHOLARSHIPS
-- ============================================================

CREATE TABLE shortlisted_scholarships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    scholarship_id UUID NOT NULL
        REFERENCES scholarships(id)
        ON DELETE CASCADE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE(user_id, scholarship_id)
);


-- ============================================================
-- 25. UNIVERSITY MATCHES
-- ============================================================

CREATE TABLE university_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    university_id UUID NOT NULL
        REFERENCES universities(id)
        ON DELETE CASCADE,

    program_id UUID
        REFERENCES programs(id)
        ON DELETE CASCADE,

    overall_score NUMERIC(5,2),

    academic_score NUMERIC(5,2),

    skill_score NUMERIC(5,2),

    career_score NUMERIC(5,2),

    budget_score NUMERIC(5,2),

    country_score NUMERIC(5,2),

    eligibility_status VARCHAR(100),

    match_explanation JSONB DEFAULT '{}'::jsonb,

    calculated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 26. SCHOLARSHIP MATCHES
-- ============================================================

CREATE TABLE scholarship_matches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    scholarship_id UUID NOT NULL
        REFERENCES scholarships(id)
        ON DELETE CASCADE,

    match_score NUMERIC(5,2),

    eligible BOOLEAN,

    match_reasons JSONB DEFAULT '[]'::jsonb,

    missing_requirements JSONB DEFAULT '[]'::jsonb,

    calculated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 27. APPLICATIONS
-- ============================================================

CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    university_id UUID NOT NULL
        REFERENCES universities(id)
        ON DELETE CASCADE,

    program_id UUID NOT NULL
        REFERENCES programs(id)
        ON DELETE CASCADE,

    scholarship_id UUID
        REFERENCES scholarships(id)
        ON DELETE SET NULL,

    intake VARCHAR(100),

    application_deadline DATE,

    status VARCHAR(100) NOT NULL DEFAULT 'planning',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 28. APPLICATION DOCUMENTS
-- ============================================================

CREATE TABLE application_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    application_id UUID NOT NULL
        REFERENCES applications(id)
        ON DELETE CASCADE,

    document_type VARCHAR(150) NOT NULL,

    file_url TEXT,

    original_filename VARCHAR(500),

    status VARCHAR(100) DEFAULT 'pending',

    required BOOLEAN DEFAULT TRUE,

    uploaded_at TIMESTAMPTZ,

    verified_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 29. RECOMMENDATION LETTERS
-- ============================================================

CREATE TABLE recommendation_letters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    application_id UUID NOT NULL
        REFERENCES applications(id)
        ON DELETE CASCADE,

    recommender_name VARCHAR(255),

    recommender_email VARCHAR(255),

    organization VARCHAR(255),

    file_url TEXT,

    status VARCHAR(100) DEFAULT 'pending',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 30. APPLICATION ROADMAP STEPS
-- ============================================================

CREATE TABLE application_steps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    application_id UUID NOT NULL
        REFERENCES applications(id)
        ON DELETE CASCADE,

    step_key VARCHAR(100) NOT NULL,

    step_order INTEGER NOT NULL,

    status VARCHAR(100) NOT NULL DEFAULT 'pending',

    completed_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE(application_id, step_key)
);


-- ============================================================
-- 31. APPLICATION NEXT STEPS
-- ============================================================

CREATE TABLE application_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    application_id UUID NOT NULL
        REFERENCES applications(id)
        ON DELETE CASCADE,

    title VARCHAR(500) NOT NULL,

    description TEXT,

    due_date DATE,

    task_order INTEGER,

    status VARCHAR(100) NOT NULL DEFAULT 'pending',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 32. AI CONVERSATIONS
-- ============================================================

CREATE TABLE ai_conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL
        REFERENCES users(id)
        ON DELETE CASCADE,

    conversation_type VARCHAR(100),

    title VARCHAR(500),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 33. AI MESSAGES
-- ============================================================

CREATE TABLE ai_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    conversation_id UUID NOT NULL
        REFERENCES ai_conversations(id)
        ON DELETE CASCADE,

    sender_role VARCHAR(50) NOT NULL,

    content TEXT NOT NULL,

    metadata JSONB DEFAULT '{}'::jsonb,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 34. SCRAPING DATA SOURCES
-- ============================================================

CREATE TABLE data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    domain VARCHAR(500) NOT NULL,

    base_url TEXT NOT NULL,

    source_type VARCHAR(100),

    is_active BOOLEAN DEFAULT TRUE,

    crawl_frequency_hours INTEGER DEFAULT 168,

    last_crawled_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 35. SCRAPE JOBS
-- ============================================================

CREATE TABLE scrape_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    source_id UUID
        REFERENCES data_sources(id)
        ON DELETE CASCADE,

    job_type VARCHAR(100),

    status VARCHAR(100) NOT NULL DEFAULT 'queued',

    started_at TIMESTAMPTZ,

    completed_at TIMESTAMPTZ,

    pages_found INTEGER DEFAULT 0,

    pages_processed INTEGER DEFAULT 0,

    error_message TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- 36. SCRAPED PAGES
-- ============================================================

CREATE TABLE scraped_pages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    source_id UUID
        REFERENCES data_sources(id)
        ON DELETE CASCADE,

    url TEXT NOT NULL,

    page_type VARCHAR(100),

    title TEXT,

    raw_html TEXT,

    clean_text TEXT,

    content_hash VARCH  AR(255),

    http_status INTEGER,

    fetched_at TIMESTAMPTZ,

    changed_at TIMESTAMPTZ,

    processing_status VARCHAR(100) DEFAULT 'pending',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE(source_id, url)
);


-- ============================================================
-- 37. AI EXTRACTION RUNS
-- ============================================================

CREATE TABLE extraction_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    scraped_page_id UUID NOT NULL
        REFERENCES scraped_pages(id)
        ON DELETE CASCADE,

    model_name VARCHAR(255),

    schema_type VARCHAR(100),

    extracted_data JSONB DEFAULT '{}'::jsonb,

    confidence_score NUMERIC(5,2),

    status VARCHAR(100),

    error_message TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ============================================================
-- STATIC QUESTION BANK
-- ============================================================

CREATE TABLE question_bank (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category VARCHAR(64) NOT NULL,
    skill_name VARCHAR(80),
    difficulty VARCHAR(24) NOT NULL DEFAULT 'intermediate',
    question_text VARCHAR(500) NOT NULL,
    options JSONB NOT NULL,
    correct_index INTEGER NOT NULL CHECK (correct_index BETWEEN 0 AND 3),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_question_bank_entry UNIQUE (category, skill_name, question_text)
);

CREATE INDEX ix_question_bank_category ON question_bank(category);
CREATE INDEX ix_question_bank_skill_name ON question_bank(skill_name);
