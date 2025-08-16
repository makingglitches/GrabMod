import importlib.metadata
import os
import json
import re
import subprocess
import time
from urllib.parse import urlparse

EPOCH = int(time.time())
BACKUP_DIR = "/Data/ThirdPartyGitRepos/PythonModules"
REPOS_JSON = "Data/repos.json"
NON_GIT_URLS = f"Data/non_git_urls_{EPOCH}.txt"

os.makedirs(BACKUP_DIR, exist_ok=True)

def sanitize_name(name):
    return re.sub(r'[^a-zA-Z0-9_.-]', '_', name)

def is_git_url(url):
    # Accepts GitHub/GitLab URLs or .git suffix
    return any(host in url for host in ["github.com", "gitlab.com", "bitbucket.org"]) or url.endswith(".git")

def run_git(cmd_args, cwd=None):
    try:
        subprocess.run(cmd_args, cwd=cwd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except subprocess.CalledProcessError:
        return False

# Load existing repos.json
if os.path.exists(REPOS_JSON):
    with open(REPOS_JSON, "r") as f:
        repo_data = json.load(f)
else:
    repo_data = {}

non_git_urls = []

# Process distributions
for dist in importlib.metadata.distributions():
    name = dist.metadata.get("Name", dist.name)
    safe_name = sanitize_name(name)

    if safe_name in repo_data:
        if repo_data[safe_name]["module_git"] is None:
            # Skipping unresolved repo
            continue
        elif 'skip' in repo_data[safe_name]:
            continue
        else:
            repo_url = repo_data[safe_name]["module_git"]
            repo_path = os.path.join(BACKUP_DIR, safe_name)
            if os.path.isdir(repo_path) and os.path.isdir(os.path.join(repo_path, ".git")):
                print(f"[PULL] {safe_name}")
                run_git(["git", "pull"], cwd=repo_path)
            else:
                print(f"[CLONE] {safe_name}")
                run_git(["git", "clone", repo_url, safe_name], cwd=BACKUP_DIR)
            continue

    # Get potential homepage URL
    homepage = dist.metadata.get("Home-page")
    if not homepage and "Project-URL" in dist.metadata:
        for entry in dist.metadata.get_all("Project-URL", []):
            if ',' in entry:
                label, url = entry.split(',', 1)
                if "source" in label.lower():
                    homepage = url.strip()
                    break

    if homepage and homepage.startswith("http"):
        if is_git_url(homepage):
            repo_data[safe_name] = {
                "module_home": homepage,
                "module_git": homepage
            }
            repo_path = os.path.join(BACKUP_DIR, safe_name)
            if os.path.isdir(repo_path) and os.path.isdir(os.path.join(repo_path, ".git")):
                print(f"[PULL] {safe_name}")
                run_git(["git", "pull"], cwd=repo_path)
            else:
                print(f"[CLONE] {safe_name}")
                run_git(["git", "clone", homepage, safe_name], cwd=BACKUP_DIR)
        else:
            repo_data[safe_name] = {
                "module_home": homepage,
                "module_git": None
            }
            non_git_urls.append(f"{safe_name}: {homepage}")
    else:
        # No usable homepage
        continue

# Save updated repos.json
with open(REPOS_JSON, "w") as f:
    json.dump(repo_data, f, indent=2)

# Save non-git URLs
if non_git_urls:
    with open(NON_GIT_URLS, "w") as f:
        f.write("\n".join(non_git_urls))

print(f"Done. Git repos updated in: {BACKUP_DIR}")
print(f"Repo info saved to: {REPOS_JSON}")
if non_git_urls:
    print(f"Non-git URLs saved to: {NON_GIT_URLS}")
