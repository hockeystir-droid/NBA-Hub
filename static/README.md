Files here are served by the backend at /static/...

    logos/{ABBR}.svg        official team logos         python -m scripts.fetch_logos
    avatars/{person_id}.png 256x256 player portraits    python -m scripts.build_avatars
    avatars/raw/            downloaded headshots (kept, so rebuilds need no network)
    mascots/{ABBR}.png      512x512 transparent PNG, one per team. Art you supply (e.g. AI-illustrated in the
                            "hand-inked sports editorial caricature" style from the spec). Missing = the team logo is shown.

Anything missing is a plain 404 and the front end falls back (initials, team abbreviation, logo).
You can drop your own portraits straight into avatars/ (named {person_id}.png); the scripts never overwrite an existing file without --force.

On-demand portraits: any NBA person id requested as /static/avatars/{id}.png that has no file yet is downloaded and stylized once by the server (app/avatars.py), then kept as a normal file. `--league` on build_avatars pre-builds everyone in one go.
