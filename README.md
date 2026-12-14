# Sam’s Job Finder

Search selected employer feeds for UK roles by keyword, category and sponsorship wording. This AI-assisted project uses Python to fetch and classify vacancies. JavaScript displays them in the browser and keeps local history. Location and sponsorship labels are estimates. Always read the advert.

## Run locally
Open this folder in VS Code. In Terminal → New Terminal run `python3 priority_finder.py`. Open http://127.0.0.1:8788 if the browser does not open. Stop the server with Control+C. Run `python3 -m unittest` to check the logic with sample data.

## Publish once
Use VS Code Source Control to initialise a repository, commit the project and publish publicly to your GitHub account as sams-job-finder on branch main. Keep render.yaml at the repository root. Exclude databases, credentials and sponsors.csv. In Render create a Blueprint from this repository, review the free plan and apply. Use the resulting service URL. Check live listings before sharing.

## Update
Edit index.html for the design, client.js for filters or priority_finder.py for job sources and classification. Restart Python for Python changes. Test locally. Commit and push to main. Render runs tests during the build and deploys successful builds. Check the deployment status and refresh your public URL.

An optional sponsors.csv beside the script enables local name matching. The hosted version has no register data by default. A match does not establish visa eligibility.
