import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('client','developer','admin')),
  status TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Suspended','Deleted')),
  photo TEXT,
  gender TEXT,
  country TEXT
);
CREATE TABLE IF NOT EXISTS skills(
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS user_skills(
  user_id INTEGER NOT NULL,
  skill_id INTEGER NOT NULL,
  PRIMARY KEY(user_id, skill_id)
);
CREATE TABLE IF NOT EXISTS dev_profiles(
  user_id INTEGER PRIMARY KEY,
  headline TEXT,
  years_experience INTEGER NOT NULL DEFAULT 0,
  availability TEXT NOT NULL DEFAULT 'Available' CHECK(availability IN ('Available','Unavailable')),
  active_projects INTEGER NOT NULL DEFAULT 0,
  profile_complete INTEGER NOT NULL DEFAULT 1,
  profile_quality INTEGER NOT NULL DEFAULT 50,
  verified INTEGER NOT NULL DEFAULT 0,
  appear_in_recommendations INTEGER NOT NULL DEFAULT 1,
  updated_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS teams(
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  lead_id INTEGER NOT NULL,
  disbanded INTEGER NOT NULL DEFAULT 0,
  appear_in_recommendations INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS team_members(
  team_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','left')),
  PRIMARY KEY(team_id, user_id)
);
CREATE TABLE IF NOT EXISTS invitations(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  team_id INTEGER NOT NULL,
  developer_id INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS projects(
  id INTEGER PRIMARY KEY,
  client_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','Closed')),
  accepts_teams INTEGER NOT NULL DEFAULT 1,
  accepts_individuals INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS project_skills(
  project_id INTEGER NOT NULL,
  skill_id INTEGER NOT NULL,
  PRIMARY KEY(project_id, skill_id)
);
CREATE TABLE IF NOT EXISTS team_applications(
  team_id INTEGER NOT NULL,
  project_id INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('applied','rejected')),
  PRIMARY KEY(team_id, project_id)
);
-- US-70
-- context_type: 'project' (client), 'team' (Team Lead, for his team), 'self' (developer, context_id = 0)
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  item_type TEXT NOT NULL CHECK(item_type IN ('developer','team','project')),
  item_id INTEGER NOT NULL,
  context_type TEXT NOT NULL CHECK(context_type IN ('project','team','self')),
  context_id INTEGER NOT NULL DEFAULT 0,
  value TEXT NOT NULL CHECK(value IN ('good','bad')),
  reason TEXT,
  comment TEXT,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  UNIQUE(user_id, item_type, item_id, context_type, context_id)
);
CREATE TABLE IF NOT EXISTS feedback_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_feedback_log ON feedback_log(user_id, ts);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  type TEXT NOT NULL,
  item_type TEXT,
  item_id INTEGER,
  context_type TEXT,
  context_id INTEGER,
  ts REAL NOT NULL
);
"""


def connect(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init(path):
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
