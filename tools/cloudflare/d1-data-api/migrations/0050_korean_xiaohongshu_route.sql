-- 扩展账号组路由，韩语小红书使用本机浏览器当前账号。
CREATE TABLE publishing_account_group_members_xiaohongshu (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_code TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ('youtube','facebook','instagram','tiktok','kuaishou','douyin','baijiahao','toutiao','wechat_channels','bilibili','xiaohongshu')),
    connector TEXT NOT NULL CHECK (connector IN ('youtube','zernio','media-publisher','userscript')),
    account_ref TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    platform_account_id TEXT NOT NULL DEFAULT '',
    account_key TEXT REFERENCES publishing_accounts(account_key),
    UNIQUE(group_code,platform,connector,account_ref),
    FOREIGN KEY(group_code) REFERENCES publishing_account_groups(code) ON DELETE CASCADE
);
INSERT INTO publishing_account_group_members_xiaohongshu SELECT * FROM publishing_account_group_members;
DROP TABLE publishing_account_group_members;
ALTER TABLE publishing_account_group_members_xiaohongshu RENAME TO publishing_account_group_members;
CREATE INDEX idx_publishing_group_members_order ON publishing_account_group_members(group_code,enabled,position,platform,id);
CREATE UNIQUE INDEX uq_publishing_group_platform_account ON publishing_account_group_members(group_code,platform,platform_account_id) WHERE platform_account_id <> '';
CREATE UNIQUE INDEX uq_publishing_group_account ON publishing_account_group_members(group_code,account_key) WHERE account_key IS NOT NULL;

INSERT INTO publishing_account_group_members(group_code, platform, connector, account_ref, display_name, position)
VALUES ('language-korean', 'xiaohongshu', 'userscript', 'default_browser', '本机浏览器当前账号', 30);
