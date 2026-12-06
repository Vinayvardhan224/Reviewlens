# ReviewLens Final Submission Checklist (Manual Post-Push Steps)

Complete these manual verification steps on the hosted environment and target physical phone before final evaluation:

- [ ] Push; wait for the Streamlit Cloud redeploy; Sharing = public; REVIEWLENS_DEMO_MODE off; SMTP and (optional) Google/Twilio/Supabase secrets set; reboot.
- [ ] Test the live app in incognito on laptop and phone.
- [ ] Run the "Deploy ReviewLens PWA" workflow; check the Pages link, preview card and the installed app (uninstall the old one first).
- [ ] Build the APK, upload it to GitHub Releases as ReviewLens.apk, test the direct link on a phone.
- [ ] Final screenshots into the report; record a backup demo video; practise the 3-minute demo and the viva answers.
- [ ] Freeze: no more code changes; ZIP backup; fresh clone and run once; wake the live app 10 minutes before presenting.

## Prepared Release Tag Command

After all manual steps above pass cleanly, tag the submission release locally/remotely with:

```bash
git tag -a v1.0.0 -m "ReviewLens v1.0.0 submission"
```
