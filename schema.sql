CREATE TABLE IF NOT EXISTS lite_usage (
    visitor TEXT NOT NULL,
    browser TEXT NOT NULL,
    created_at BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS lite_usage_time ON lite_usage(created_at);
CREATE INDEX IF NOT EXISTS lite_usage_visitor ON lite_usage(visitor);
CREATE INDEX IF NOT EXISTS lite_usage_browser ON lite_usage(browser);

CREATE TABLE IF NOT EXISTS lite_cache (
    key TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    expires BIGINT NOT NULL
);

CREATE INDEX IF NOT EXISTS lite_cache_expiry ON lite_cache(expires);
