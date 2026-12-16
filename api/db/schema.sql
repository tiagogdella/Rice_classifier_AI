-- Reports table (spec 07). Runs once, when the Postgres volume is created.
CREATE TABLE IF NOT EXISTS reports (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at       timestamptz NOT NULL DEFAULT now(),
    sample_weight_g  numeric(7, 2),
    n_grains         integer NOT NULL,
    measured         jsonb NOT NULL,                -- % by weight from the scans
    manual           jsonb NOT NULL,                -- % typed in by the grader ({} if none yet)
    type             text NOT NULL,                 -- 1..5, Out of Type, INCOMPLETE
    near_limit       text[] NOT NULL DEFAULT '{}',  -- columns the grader should check (ADR 006)
    scans            jsonb NOT NULL,                -- per scan: grains, clump % (no file names)
    confirmed_by     text,                          -- the grader who signed; NULL until then
    protocol_version text NOT NULL                  -- which scan protocol and rules made it
);