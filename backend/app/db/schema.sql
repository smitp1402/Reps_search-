-- Relational tables. Column names follow the data model given with the challenge.
-- The loader rejects bad rows before inserting; these constraints are the second layer.
-- Safe to run more than once.

CREATE TABLE IF NOT EXISTS company (
    id          text PRIMARY KEY,
    name        text NOT NULL,
    description text NOT NULL DEFAULT ''
);

-- Named "users" because "user" is a reserved word in PostgreSQL.
CREATE TABLE IF NOT EXISTS users (
    id           text PRIMARY KEY,
    username     text NOT NULL UNIQUE,
    display_name text NOT NULL,
    role         text NOT NULL,
    segment      text NOT NULL,
    created_at   timestamptz NOT NULL,
    is_active    boolean NOT NULL,
    company_id   text NOT NULL REFERENCES company (id)
);

CREATE TABLE IF NOT EXISTS play (
    id          text PRIMARY KEY,
    company_id  text NOT NULL REFERENCES company (id),
    title       text NOT NULL,
    description text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL,
    is_active   boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS asset (
    id         text PRIMARY KEY,
    type       text NOT NULL CHECK (type IN ('pdf', 'video', 'audio', 'image', 'text', 'flashcard')),
    file_name  text NOT NULL,
    created_at timestamptz NOT NULL,
    company_id text NOT NULL REFERENCES company (id),
    -- Filled by the loader: what really exists on disk for this asset.
    has_json   boolean NOT NULL DEFAULT false,
    raw_file   text,
    thumbnail  text
);

CREATE TABLE IF NOT EXISTS rep (
    id          text PRIMARY KEY,
    prompt_text text NOT NULL,
    rep_title   text NOT NULL,
    rep_type    text NOT NULL CHECK (rep_type IN ('watch', 'practice')),
    play_id     text NOT NULL REFERENCES play (id),
    company_id  text NOT NULL REFERENCES company (id),
    asset_id    text REFERENCES asset (id),
    created_at  timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS play_assignment (
    id            text PRIMARY KEY,
    user_id       text NOT NULL REFERENCES users (id),
    play_id       text NOT NULL REFERENCES play (id),
    assigned_date timestamptz NOT NULL,
    status        text NOT NULL CHECK (status IN ('assigned', 'in_progress', 'completed')),
    completed_at  timestamptz,
    UNIQUE (user_id, play_id)
);

CREATE TABLE IF NOT EXISTS submission (
    id              text PRIMARY KEY,
    user_id         text NOT NULL REFERENCES users (id),
    rep_id          text NOT NULL REFERENCES rep (id),
    submitted_at    timestamptz NOT NULL,
    submission_type text NOT NULL CHECK (submission_type IN ('video', 'audio', 'text')),
    asset_id        text NOT NULL REFERENCES asset (id),
    company_id      text NOT NULL REFERENCES company (id)
);

CREATE TABLE IF NOT EXISTS feedback (
    id            text PRIMARY KEY,
    submission_id text NOT NULL REFERENCES submission (id),
    company_id    text NOT NULL REFERENCES company (id),
    score         integer NOT NULL CHECK (score BETWEEN 0 AND 10),
    text          text NOT NULL,
    created_at    timestamptz NOT NULL
);

-- One row per loader run: when it ran, a fingerprint of the input files, and the report.
CREATE TABLE IF NOT EXISTS load_run (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at        timestamptz NOT NULL DEFAULT now(),
    finished_at       timestamptz,
    input_fingerprint text NOT NULL,
    status            text NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    report            jsonb
);

-- Values changed on the settings page. They override the environment defaults.
CREATE TABLE IF NOT EXISTS app_settings (
    name       text PRIMARY KEY,
    value      text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- Votes and corrections users give on answers. No foreign keys on purpose: a data
-- reload empties the tables above, and the users' feedback must survive it.
CREATE TABLE IF NOT EXISTS answer_feedback (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     text NOT NULL,
    company_id  text NOT NULL,
    question    text NOT NULL,
    answer      text NOT NULL,
    tier        text,
    citations   jsonb NOT NULL DEFAULT '[]',
    vote        text CHECK (vote IN ('up', 'down')),
    correction  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    CHECK (vote IS NOT NULL OR correction IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS answer_feedback_user_idx ON answer_feedback (user_id);

-- Indexes for the lookups that decide what a user may see.
CREATE INDEX IF NOT EXISTS users_company_idx ON users (company_id);
CREATE INDEX IF NOT EXISTS play_assignment_user_idx ON play_assignment (user_id);
CREATE INDEX IF NOT EXISTS rep_play_idx ON rep (play_id);
CREATE INDEX IF NOT EXISTS submission_user_idx ON submission (user_id);
CREATE INDEX IF NOT EXISTS feedback_submission_idx ON feedback (submission_id);
