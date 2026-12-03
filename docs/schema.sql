-- Schema for the daily intelligence feed.
-- Three tables: accepted items, rejected items with a reason, and generated reports.
-- The interesting part is on source_files: canonical_url and content_hash are what
-- make dedup deterministic, and source_list is what keeps provenance after a merge.

CREATE TABLE IF NOT EXISTS source_files (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    title               TEXT NOT NULL,
    source_url          TEXT NOT NULL UNIQUE,
    source_name         TEXT DEFAULT '',
    publish_date        TEXT DEFAULT '',
    category            TEXT DEFAULT '',
    dimension           TEXT DEFAULT '',
    importance          TEXT DEFAULT '',
    keywords            TEXT DEFAULT '',
    summary             TEXT DEFAULT '',
    content             TEXT DEFAULT '',
    company             TEXT DEFAULT '',
    source_trust_level  TEXT DEFAULT '',   -- T0 primary / T1 secondary / T2 reprint / T3 social
    canonical_url       TEXT DEFAULT '',   -- stripped of tracking params, used for exact merge
    content_hash        TEXT DEFAULT '',   -- normalised body hash, survives headline rewrites
    is_original         INTEGER DEFAULT 1,
    source_list         TEXT DEFAULT '',   -- JSON array of every outlet after a merge
    industry_weight     INTEGER DEFAULT 0,
    weight_detail       TEXT DEFAULT '',
    collect_time        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Every rejected item carries a reason. Without this, "why was today's count low"
-- can only be answered by re-running the pipeline and hoping.
CREATE TABLE IF NOT EXISTS rejected_signals (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT DEFAULT '',
    source_url   TEXT DEFAULT '',
    source_name  TEXT DEFAULT '',
    company      TEXT DEFAULT '',
    reason       TEXT NOT NULL,
    detail       TEXT DEFAULT '',
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type   TEXT NOT NULL,
    report_date   TEXT NOT NULL,
    title         TEXT DEFAULT '',
    file_path     TEXT DEFAULT '',
    content       TEXT DEFAULT '',
    format        TEXT DEFAULT 'md',
    signal_count  INTEGER DEFAULT 0,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_source_files_date       ON source_files(publish_date);
CREATE INDEX IF NOT EXISTS idx_source_files_dimension  ON source_files(dimension);
CREATE INDEX IF NOT EXISTS idx_source_files_importance ON source_files(importance);
CREATE INDEX IF NOT EXISTS idx_reports_type_date       ON reports(report_type, report_date);
