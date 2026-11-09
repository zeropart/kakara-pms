# Kakara VHP PMS — clickable mockup

Single-file front-end mockup of the icddr,b Kakara VHP patient management system.
Open index.html in a browser (serve the folder with any static server so drugs.json loads, e.g. `python -m http.server`).

Demo accounts: desk / desk123 (medical assistant), doctor / doc123 (doctor).
All data is held in the browser (localStorage) — there is no backend yet. "Reset demo data" restores the sample patients.

Files
- index.html   the whole mockup: UI, styles, logic, sample data, English/Bangla strings, print layout
- drugs.json   24,712 Bangladesh brands from BDDrugBank v1.0.0 (medex.com.bd snapshot, Sept 2025), CC BY 4.0,
               https://zenodo.org/records/20749707 — fields: [brand, strength, dosage form, generic, manufacturer, unit price BDT]

What the mockup defines (treat as the functional spec)
- Roles: medical assistant (front desk + records) and doctor (consultation + records); separate logins
- Front desk: phone lookup → auto-fill or register; serial per day; vitals incl. RBS; forward to doctor; edit until printed; print preview; mark as printed
- Doctor: queue in serial order; vitals, chief complaint, history, previous visits; general checks; diagnosis; medicines with Medex autocomplete,
  1+0+1 frequency (custom allowed), timing, days, "continue previous medications"; investigations; advice presets (print in Bangla) + free text;
  follow-up (custom allowed); send to front desk; editable until printed
- Records: search by date / name / phone / complaint / diagnosis; open any prescription
- Print form: icddr,b prescription layout with logo; VHP Name "Kakara"; patient ID KKR-0001; Rx lines and advice in Bangla
- UI: English/Bangla toggle, light/dark toggle, ? help tooltips, phone-responsive
