# Campus Placement Portal

A role-based placement system for a college Placement Cell (TPO), recruiters (HR) and students.

**Stack:** React + Tailwind CSS · Django + Django REST Framework · Node.js (Express + Socket.IO) · SQLite or PostgreSQL · JWT

```
Browser ──► Node.js :4000 ──► Django :8000 ──► SQLite / PostgreSQL
   ▲          │  serves React, proxies /api          │
   └──────────┘  live updates (Socket.IO) ◄──────────┘ notifies after each commit
```

## Run it

Needs Python 3.10+ and Node.js 20.12+. Use two terminals.

**Terminal 1: Django**
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate        # also creates ../.env with random secrets
python manage.py seed_demo      # demo data
python manage.py runserver
```

**Terminal 2: Node.js** (start after Django has run `migrate`)
```bash
cd realtime
npm install
npm start
```

Open **http://localhost:4000**. A built copy of the React app is in the zip. After editing the frontend:
`cd frontend && npm install && npm run build` (or `npm run dev` for hot reload at :5173).

## Demo logins (password `Demo@1234`)

| Role | Email |
|---|---|
| Placement Cell | tpo@college.example |
| Company (approved) | hr@technova.example, hr@cloudpeak.example |
| Company (pending) | hr@datasprint.example |
| Students | aarav@, priya@, rohan@, isha@, kabir@, meera@, vivek@student.example |

## 3-minute interview demo

1. Log in as `vivek` (unverified): no drives, with the reason shown.
2. As TPO, verify Vivek. His screen updates by itself.
3. Vivek clicks **One-Click Apply**. The HR screen (TechNova) updates live.
4. HR shortlists him, schedules an interview, and exports the Excel sheet.
5. Show the TPO analytics.

Use two different browsers (or a private window) so two roles can be logged in at once.

## Database design

- `User` 1–1 `Student` or `Company`
- `Company` 1–N `JobDrive` 1–N `DriveBranch` (eligible branches)
- `Student` N–M `JobDrive` through `Application`, unique per pair
- `Application` 1–N `ApplicationEvent` (history timeline)
- `Policy`: college-wide minimum CGPA, maximum backlogs, placed-student rule

## Questions you may be asked

**How does eligibility work?** `portal/eligibility.py` defines each rule once, as a Python check (explains a rejection to the student) and a Django `Q` filter (lets the database build HR's list). A test confirms both agree. The stricter of company and college rules wins.

**How is access controlled?** The JWT only identifies the user. The role is read from the database on each request. HR can reach only their own drives, and only resumes of students who applied to them. The server re-checks eligibility on apply.

**What if a student edits CGPA after verification?** Verification is removed. The TPO also sends the marks they saw, so a last-moment edit cannot be approved by mistake.

**What stops double applications?** A unique constraint on `(student, drive)`, not just a disabled button.

**How are statuses kept valid?** A state machine: Applied → Shortlisted → Interview Scheduled → Selected, with Rejected possible before Selected. Bulk updates run in one transaction, with row locks on PostgreSQL.

**Why both Django and Node?** Django handles data, rules and admin APIs. Node holds many open WebSocket connections and is the single public entry point. Node is notified only after the database commit, and the app still works if a notification fails.

**Security details:** passwords are hashed by Django, login is rate limited, resumes must be PDFs under 2 MB and are stored in the database, exports block spreadsheet formula injection.

## Deploy on Render (free)

**1. Push this folder to a new, empty GitHub repository** (create it on github.com first, without a README):
```bash
git init
git add .
git commit -m "Campus placement portal"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/placement-portal.git
git push -u origin main
```

**2. On render.com:** sign in with GitHub, then **New → Blueprint** and pick the repository.
Render reads `render.yaml` and creates the web service and PostgreSQL database.

**3. When asked for `DEMO_PASSWORD`,** type your own password of 10+ characters. It is the password for all demo accounts.

**4. Apply,** wait for the build to finish, and open the `onrender.com` link shown on the service page.

Know the free plan limits:
- The service sleeps after 15 minutes without traffic and takes about a minute to wake. Open it before an interview.
- **The free database expires 30 days after you create it.** Upgrade it, or create a new one near your interview date.
- Do not publish the demo password: the same one opens the Placement Cell account.

Later changes: `git add . && git commit -m "message" && git push`, and Render redeploys.

## PostgreSQL

Create a database, add this line to `.env`, then run `migrate` again:
```
DATABASE_URL=postgresql://user:password@localhost:5432/placement
```

## Tests

```bash
cd backend && pytest      # 13 API tests
cd realtime && npm test   # 3 live-update tests
```

## Before putting it online

The Render setup is suitable for a portfolio demo. For real students' data, use paid hosting with backups and add email verification and password reset. The login token is kept in `localStorage`; an HttpOnly cookie is the safer choice.
