# 🚀 ProjectIQ — Setup Checklist (step-by-step)

> Ye file aapke project ke andar hai. VS Code mein kholo aur jaise-jaise complete karo, tick karte jao.
> Ek bhi phase atke to chat mein screenshot bhejo — main wahan se help karunga.

---

## Phase A — Supabase project banao (free, 5 minute) ⬜

Real accounts + permanent database ka poora setup. Do baar click karke keys mil jayengi.

- [ ] **A1.** Browser mein kholo: **https://supabase.com** → **Start your project** → GitHub/Google se sign-up karo (free hai)
- [ ] **A2.** **New project** pe click → Project name: `projectiq` → Database Password: **apna khud ka strong password likh lo kahin** (ye DB ka hai, app ke liye nahi chahiye) → Region: **Mumbai (ap-south-1)** ya Singapore → **Create new project**
- [ ] **A3.** 2 minute wait karo ("Setting up project" spinner chalega)
- [ ] **A4.** Left sidebar → **SQL Editor** (icon: `{}` ya terminal jaisa) → **+ New query** → is file ka POORA content paste karo: apne project ke **`supabase/schema.sql`** se (VS Code mein kholo, `Cmd+A`, `Cmd+C`) → **Run** button (ya `Cmd+Enter`)
  - ✅ Success dikhega: "Success. No rows returned" — matlab 9 tables ban gayi
- [ ] **A5.** Keys collect karo — **Project Settings (⚙️) → API** section:
  - `Project URL` → ye **SUPABASE_URL** hai
  - `anon` / `publishable` public key → ye **NEXT_PUBLIC_SUPABASE_ANON_KEY** hai (frontend ke liye)
  - `service_role` / `secret` key → ye **SUPABASE_SERVICE_ROLE_KEY** hai ⚠️ **YE SABSE SECRET HAI** — kisi ko mat dikhao, chat mein bhi paste mat karo
  - JWT Secret: **Settings → API → JWT Settings** → *Legacy JWT secret* reveal karo → **SUPABASE_JWT_SECRET**
    (agar dashboard mein "asymmetric keys" dikh rahe hon aur legacy secret na mile — koi baat nahi! Backend ab JWKS mode bhi support karta hai, wo field khali chhod do)

**5 values note kar lo** (Notepad/Notes app pe) — ab inhe files mein daalna hai 👇

## Phase B — Keys apne project mein paste karo (2 minute) ⬜

VS Code mein dono files kholo aur bharo:

- [ ] **B1.** `backend/.env` kholo → ye 3 line bharo:
  ```
  SUPABASE_URL=https://abcdxyz.supabase.co
  SUPABASE_SERVICE_ROLE_KEY=eyJ...  (service_role/secret key)
  SUPABASE_JWT_SECRET=...           (legacy JWT secret — ya khali chhod do agar JWKS mode use kar rahe ho)
  ```
- [ ] **B2.** `frontend/.env.local` kholo → ye 2 line bharo (backend wale URL se MATCH hone chahiye):
  ```
  NEXT_PUBLIC_SUPABASE_URL=https://abcdxyz.supabase.co
  NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...  (anon/publishable key)
  ```
- [ ] **B3.** `Cmd+S` dono files save karo

## Phase C — Servers restart + verify (2 minute) ⬜

⚠️ `.env` changes sirf RESTART ke baad lagte hain!

- [ ] **C1.** Backend terminal (`Ctrl+C` → phir):
  ```bash
  python -m uvicorn app.main:app --reload --port 8000
  ```
- [ ] **C2.** Frontend terminal (`Ctrl+C` → phir):
  ```bash
  npm run dev
  ```
- [ ] **C3.** Browser mein kholo: **http://localhost:8000/health**
  - ✅ **`"demo_mode": false`** aur **`"auth_required": true`** dikhna chahiye — ye do cheezein confirm karti hain ki production mode ON hai!

## Phase D — Pehla REAL account + test (5 minute) ⬜

- [ ] **D1.** `localhost:3000/signup` kholo → apne REAL email + password se account banao
  - 💡 Agar "Confirm your email" wala email aaye → inbox se link pe click karo. (Isko off bhi kar sakte ho: Supabase Dashboard → **Authentication → Sign In / Up** → "Confirm email" toggle off — local testing ke liye theek hai)
  - ⚠️ Agar signup pe error aaye: Supabase Dashboard → **Authentication → URL Configuration** → "Site URL" mein `http://localhost:3000` add karo
- [ ] **D2.** Dashboard khulega — ab **khali hoga** (demo project bhi nahi, kyunki ye AAPKA account hai) ✅
- [ ] **D3.** **+ Analyze New Project** → apna GitHub repo (`owner/repo`) ya ZIP analyze karo
- [ ] **D4.** 🏆 **THE ULTIMATE TEST**: dono servers band karo (`Ctrl+C` dono mein) → wapas start karo → login karo → **aapka project aur metrics AB BHI WAHIN HAIN!** (pehli baar data permanent hua 🎉)

## Phase E — GitHub connect (app ke ANDAR, 2 minute) ⬜

Ab ye `.env` me karne ki zaroorat NAHI — app ke UI se hi hota hai:

- [ ] **E1.** github.com → profile photo → **Settings** → **Developer settings** → **Personal access tokens → Fine-grained tokens** → **Generate new token**
- [ ] **E2.** Repository access: **All repositories** (ya sirf select karo) → Permissions → **Contents: Read-only** (aur kuch nahi) → Generate → token copy
- [ ] **E3.** App mein: **Settings → Connected accounts → GitHub → Connect** → token paste → **Save**
- [ ] **E4.** ✅ "Connected as &lt;username&gt;" dikhe
- [ ] **E5.** **Add Project → GitHub → Load repositories** → aapki SAARI repos dikhengi (search bhi kar sakte ho) → kisi bhi pe **Analyze** dabao

🔒 Token server pe encrypted store hota hai, browser ko wapas kabhi nahi jata. Disconnect kabhi bhi kar sakte ho.
💡 Public repos ke liye ye sab optional hai — bina connect kiye bhi `owner/name` type karke analyze kar sakte ho.
💡 Rate limit ka error aaye to connect kar lo: bina token 60 requests/hour, connected = 5000/hour.

## Phase F — LLM key (optional luxury — skip kar sakte ho) ⬜

Bina iske bhi app poori chalti hai (summaries deterministic banti hain, metrics pe koi fark nahi).

- [ ] platform.openai.com → account → **API keys** → Create → paste in `LLM_API_KEY=` → backend restart
- (Ye paid hai — pay-per-use. Local testing mein minimal cost hoti hai, but optional hai)

## Phase G — Google sign-in (baad mein, jab app public karo) ⬜

Abhi skip karo. Deploy karte waqt: Supabase → **Authentication → Sign In / Providers → Google** → enable → Google Cloud Console se OAuth client ID banao. Main tab help kar dunga.

---

## ✅ Setup complete — kya mila?

| Feature | Pehle (demo mode) | Ab |
|---|---|---|
| Accounts | Fake (browser local) | Real email signup, password reset |
| Data | Memory mein (restart = gaya) | **Permanent database** |
| Privacy | Sab share karte hain ek workspace | **Har user ka apna isolated data** |
| GitHub | Public repos only | + Private repos (Phase E) |

## 🔒 Yaad rakho (security rules)

1. `service_role key` aur `JWT secret` = **bank ka OTP** — kabhi share/commit nahi
2. `.env` files GitHub pe **kabhi nahi jayengi** (.gitignore already rakhta hai) — shart ye hai ki unko rename na karo
3. Kisi bhi key ko chat mein paste mat karo — file mein hi rakhne do

Atka ho to: **screenshot bhejo + kaunsa phase** likho — main turant fix bataunga 🚀
