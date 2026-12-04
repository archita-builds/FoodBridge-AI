-# FoodBridge AI — Intelligent Surplus Food Rescue & Redistribution Platform

FoodBridge AI is a full-stack web application built with **Python Flask, SQLite, HTML5, CSS3, and Vanilla JavaScript**. It connects food donors (restaurants, hotels, event organizers) with verified NGOs using a **Rule-Based AI Matching & Smart Food Splitting Engine**.

## Features
- **Donor Module:** Registration, secure login, surplus food posting, AI match breakdown, and live status tracking (`Pending → Matched → Accepted → Collected → Delivered`).
- **NGO Module:** Registration, profile & storage capacity management, accept/reject matched requests (with automatic reallocation on rejection), and delivery lifecycle updates.
- **Rule-Based AI Smart Matching & Splitting:** Evaluates NGOs across Distance (35%), Available Capacity (25%), Expiry Urgency (20%), Dietary Category Fit (15%), and Volunteer Availability (5%). Automatically splits large donations across multiple NGOs without ever exceeding an NGO's available capacity.
- **Admin Dashboard:** Real-time SQLite KPIs, Chart.js analytics, user suspension/activation, NGO verification, and full audit logs.

## Setup & Run Locally (Windows & VS Code)
1. Extract `FoodBridge-AI.zip` and open the `FoodBridge-AI` folder in **VS Code**.
2. Open the VS Code Terminal (`Ctrl + ~`) and create a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. Install required packages:
   ```powershell
   pip install -r backend/requirements.txt
   ```
4. Run automated workflow tests:
   ```powershell
   pytest tests/test_workflows.py
   ```
5. Start the Flask server:
   ```powershell
   python backend/app.py
   ```
6. Open `http://127.0.0.1:5000` in your browser.

## Demo Accounts `[DEMO]`
- **Donor:** `donor1@foodbridge.org` / `Donor@123`
- **NGO 1:** `ngo1@foodbridge.org` / `Ngo@123`
- **NGO 2:** `ngo2@foodbridge.org` / `Ngo@123`
- **Admin:** `admin@foodbridge.org` / `Admin@123`

## Upload to GitHub
```bash
git init
git add .
git commit -m "Initial commit: FoodBridge AI complete project"
git branch -M main
git remote add origin https://github.com/<your-username>/FoodBridge-AI.git
## Live Demo

[Visit FoodBridge AI](https://foodbridge-ai-cvnm.onrender.com)
git push -u origin main
```
