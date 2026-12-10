"""Demo data. Ids are stable because the tests and the README refer to them."""
from .clock import clock

SKILLS = ["React", "TypeScript", "Node.js", "PostgreSQL", "Docker", "Python", "Django", "AWS",
          "Kubernetes", "Flutter", "Figma", "Vue.js", "Java", "Spring Boot", "GraphQL", "QA Automation"]

BASE_TS = 1_760_000_000.0


def seed(conn):
    sid = {}
    for i, name in enumerate(SKILLS, start=1):
        conn.execute("INSERT INTO skills(id,name) VALUES(?,?)", (i, name))
        sid[name] = i

    def user(uid, name, role, status="Active", gender=None, country=None):
        conn.execute("INSERT INTO users(id,name,role,status,photo,gender,country) VALUES(?,?,?,?,NULL,?,?)",
                     (uid, name, role, status, gender, country))

    def dev(uid, name, skills, headline, years, quality, availability="Available", projects=0,
            complete=1, verified=0, appear=1, status="Active", updated=0, gender=None, country=None):
        user(uid, name, "developer", status, gender, country)
        conn.execute("INSERT INTO dev_profiles(user_id,headline,years_experience,availability,active_projects,"
                     "profile_complete,profile_quality,verified,appear_in_recommendations,updated_at) "
                     "VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (uid, headline, years, availability, projects, complete, quality, verified, appear,
                      BASE_TS + updated))
        for s in skills:
            conn.execute("INSERT INTO user_skills(user_id,skill_id) VALUES(?,?)", (uid, sid[s]))

    user(1, "Admin", "admin")
    user(2, "Nile Commerce", "client")
    user(3, "Cairo Fintech", "client")

    # --- Team 1 "Pixel Pioneers": lead Omar, member Salma, Karim LEFT
    dev(10, "Omar Hassan", ["React", "TypeScript"], "Frontend lead", 7, 85, verified=1, updated=100)
    dev(11, "Salma Ahmed", ["Figma", "Vue.js"], "Product designer", 4, 80, updated=90)
    dev(12, "Karim Nabil", ["Node.js", "PostgreSQL"], "Backend engineer (left the team)", 5, 70, updated=80)
    # --- Team 3 "Solo Starter": a single member (not Active yet)
    dev(13, "Tamer Wael", ["Python", "Django"], "Aspiring team lead", 3, 60, updated=70)
    # --- candidates
    dev(14, "Nour Khaled", ["Node.js", "PostgreSQL", "Docker"], "Full-stack backend engineer", 6, 90,
        verified=1, updated=500)
    dev(15, "Youssef Adel", ["Node.js", "Python"], "API developer", 4, 70, projects=3, updated=400)
    dev(16, "Mariam Samir", ["Docker", "AWS", "Kubernetes"], "DevOps engineer", 8, 85,
        availability="Unavailable", updated=300)
    dev(17, "Hana Mostafa", ["Python", "Django", "PostgreSQL"], "Data-driven web developer", 5, 75, updated=200)
    # --- developers who must NOT appear
    dev(18, "Ali Tarek", ["Node.js", "Docker"], "Incomplete profile", 5, 40, complete=0, updated=10)
    dev(19, "Dina Fawzy", ["Node.js", "PostgreSQL"], "Opted out of recommendations", 5, 80, appear=0, updated=10)
    dev(21, "Mostafa Ezz", ["Node.js", "Docker"], "Suspended account", 5, 80, status="Suspended", updated=10)
    dev(22, "Laila Gamal", ["Node.js", "Docker"], "Already has a pending invitation", 5, 80, updated=10)
    # --- Team 2 "Full House": 10 active members (team is full)
    dev(30, "Rana Lotfy", ["Java", "Spring Boot"], "Java architect", 9, 90, updated=20)
    for i in range(31, 40):
        dev(i, "Member %d" % i, ["Java"], "Java developer", 3, 50, updated=20)

    conn.execute("INSERT INTO teams(id,name,lead_id) VALUES(1,'Pixel Pioneers',10)")
    conn.execute("INSERT INTO teams(id,name,lead_id) VALUES(2,'Full House',30)")
    conn.execute("INSERT INTO teams(id,name,lead_id) VALUES(3,'Solo Starter',13)")
    for uid, status in [(10, "active"), (11, "active"), (12, "left")]:
        conn.execute("INSERT INTO team_members VALUES(1,?,?)", (uid, status))
    for uid in [30] + list(range(31, 40)):
        conn.execute("INSERT INTO team_members VALUES(2,?,'active')", (uid,))
    conn.execute("INSERT INTO team_members VALUES(3,13,'active')")

    conn.execute("INSERT INTO invitations(team_id,developer_id,status,created_at) VALUES(1,22,'pending',?)",
                 (BASE_TS,))

    def project(pid, client, title, skills, status="Open", teams=1, indiv=1):
        conn.execute("INSERT INTO projects VALUES(?,?,?,?,?,?)", (pid, client, title, status, teams, indiv))
        for s in skills:
            conn.execute("INSERT INTO project_skills VALUES(?,?)", (pid, sid[s]))

    project(1, 2, "E-commerce Platform Rebuild", ["React", "TypeScript", "Node.js", "PostgreSQL", "Docker"])
    project(2, 3, "Fintech Mobile App", ["Flutter", "Node.js", "AWS"])
    project(3, 2, "Data Dashboard", ["Python", "Django", "PostgreSQL", "React"], teams=0)
    project(4, 3, "Legacy Migration", ["Java", "Spring Boot"], status="Closed")
    project(5, 3, "Design System", ["Figma", "React", "Vue.js"])
    project(6, 2, "Kubernetes Platform", ["Kubernetes", "Docker", "AWS"])
    project(7, 3, "Team Covered Project", ["React", "Figma"])  # Team 1 already covers everything

    conn.execute("INSERT INTO team_applications VALUES(1,5,'applied')")
    conn.execute("INSERT INTO team_applications VALUES(1,6,'rejected')")
    conn.commit()
