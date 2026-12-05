# StudyVerse local workspace

The local workspace uses a synthetic identity and stores its data in the Git-ignored
`data/local-workspace.sqlite3` file. The deployed study assistant runs through
`app.py`. Run the local workspace directly from the checkout with a working
Python 3.11 or newer installed.

```powershell
$svVenv = Join-Path $env:LOCALAPPDATA 'StudyVerse\venv-sv003a'
python -m venv $svVenv
$svPython = Join-Path $svVenv 'Scripts\python.exe'
& $svPython -m pip install -r requirements.txt -r requirements-dev.txt
& $svPython -m pytest -q -p no:cacheprovider
& $svPython -m streamlit run local_workspace.py --server.address 127.0.0.1 --browser.gatherUsageStats false -- --local-dev
```

In the local workspace, create a subject, select it, and add two messages.
Stop Streamlit with Ctrl+C and run the same launch command again to verify the
subject and messages persist in order.

To investigate Google sign-in locally, run the regular entry point on port 8501
and open `http://localhost:8501`. The local Google OAuth client must allow
`http://localhost:8501/oauth2callback` exactly. Use only development credentials
and a non-production Supabase project when testing a completed Google login.
A successful login to the regular app initializes a Supabase record and updates
its streak.