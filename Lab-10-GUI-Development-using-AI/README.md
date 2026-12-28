# Lab 10 — GUI Development using AI

- **University:** UIT University, Department of Computer Science
- **Course:** CSE-301 — Software Construction and Development (Fall 2026)
- **Student:** Muneeb Ahmed Siddiqui (`24SP-030-SE`)
- **Date:** December 7, 2026
- **Gen-AI Tool Used:** Figma Make
- **Live Demo:** [https://uitu-portal.vercel.app/](https://uitu-portal.vercel.app/)

## Objective
Graphical User Interface (GUI) Development using AI — replicate the UITU Student Portal and add desired features.

## Portal Modules & Features
Built with **React 19**, **TypeScript**, **Vite 8**, **Tailwind CSS 4**, **React Router 7**, **Lucide Icons**, and **pnpm**:
- **Overview:** Dashboard (KPIs, GPA progression, timeline, action center), Timetable (week/day switcher), Attendance (75% eligibility tracking & leave application)
- **Academics:** My Courses, Course Registration (12–21 credit limits & validation), Add / Drop & Withdrawal
- **Examinations:** Assessment Results (sortable table), Seating Plan & Datesheet, Admit Card (automatic eligibility holds & print view), Unofficial Transcript (A4 print layout)
- **Finance:** General Ledger, Fee Vouchers, Simulated Payment Gateway (card, bank transfer, mobile wallet)
- **Student Services:** Requests, Documents, Notifications, Support (FAQ & ticket dialog), Profile, Settings, International, Policies

## Contents
- `Lab-Manual.pdf` — Completed Lab 10 submission PDF with UI screenshots
- `Code/UITU PORTAL/httpsuitu-portal.vercel.app.txt` — Live Vercel deployment link
- `Code/UITU PORTAL/UIT portal/` — Complete React + TypeScript + Vite source code, `UI_AUDIT.md`, `AGENTS.md`, `vercel.json`, and `artifacts/`

## How to Run Locally
```bash
cd "Code/UITU PORTAL/UIT portal"
pnpm install
pnpm dev
```
To build for production or type-check:
```bash
pnpm typecheck
pnpm build
```
