from datetime import datetime
import json
import os
from pathlib import Path

import requests
from flask import Blueprint, jsonify, render_template

bp = Blueprint("issue_tracker", __name__)


CACHED_ISSUES_FILE = Path(__file__).parent / "cached_issues.json"
PER_PAGE = 20
REPOS = [
    {"owner": "opensafely-core", "name": "opencodelists"},
    {"owner": "opensafely-core", "name": "ehrql"},
    {"owner": "opensafely-core", "name": "airlock"},
]
GITHUB_GQL = "https://api.github.com/graphql"
GQL_QUERY = """query {
  %s
}""" % "\n".join(
    f"""
  {repo["name"]}: repository(owner:"{repo["owner"]}", name:"{repo["name"]}") {{
    issues(first:{PER_PAGE}, states:OPEN, labels:["enhancement"]) {{
      edges {{
        node {{
          author {{ login url }}
          body
          bodyHTML
          createdAt
          title
          url
          number
          reactions(content: THUMBS_UP) {{ totalCount }}
        }}
      }}
    }}     
  }}"""
    for repo in REPOS
)


def call_github_graphql():
    pat = os.environ.get("GITHUB_PAT")
    if not pat:
        raise ValueError("GITHUB_PAT must be set as an environment variable")
    headers = {
        "Authorization": f"Bearer {pat}",
        "Content-Type": "application/json",
    }
    resp = requests.post(
        GITHUB_GQL, json={"query": GQL_QUERY}, headers=headers, timeout=20
    )
    # Grab the headers related to rate limits for debugging purposes
    rate_limit_info = {
        "X-RateLimit-Limit": resp.headers.get("X-RateLimit-Limit"),
        "X-RateLimit-Remaining": resp.headers.get("X-RateLimit-Remaining"),
        "X-RateLimit-Reset": resp.headers.get("X-RateLimit-Reset"),
    }
    # calc how long until reset
    if rate_limit_info["X-RateLimit-Reset"]:
        reset_time = int(rate_limit_info["X-RateLimit-Reset"])
        current_time = int(datetime.now().timestamp())
        rate_limit_info["seconds_until_reset"] = reset_time - current_time

    # how many requests per second could we make from now until reset?
    if (rate_limit_info["X-RateLimit-Remaining"] is not None) and (
        rate_limit_info["seconds_until_reset"] is not None
    ):
        remaining = int(rate_limit_info["X-RateLimit-Remaining"])
        seconds_until_reset = rate_limit_info["seconds_until_reset"]
        if seconds_until_reset > 0:
            rate_limit_info["requests_per_second"] = remaining / seconds_until_reset
        else:
            rate_limit_info["requests_per_second"] = float("inf")
    print(f"GitHub API rate limit info: {rate_limit_info}")
    return resp.json()["data"].items()


def fetch_issues_from_github():
    # TODO currently fewer than 100 matches so no need for paging. But should add.
    github_data = call_github_graphql()
    issues = [
        {
            "title": node["node"]["title"],
            "url": node["node"]["url"],
            "repo": repo_name,
            "number": node["node"]["number"],
            "thumbs": node["node"]["reactions"]["totalCount"],
            "author": node["node"]["author"]["login"],
            "authorURL": node["node"]["author"]["url"],
            "body": node["node"]["body"],
            "bodyHTML": node["node"]["bodyHTML"],
            "createdAt": node["node"]["createdAt"],
        }
        for repo_name, repo_data in github_data
        for node in repo_data["issues"]["edges"]
    ]

    issue_object = {
        "datetimestamp": datetime.now().timestamp(),
        "issues": sorted(issues, key=lambda x: x["thumbs"], reverse=True),
    }

    return issue_object


def fetch_issues():
    # If cached issues exist and are less than 1 minute old, return them
    if CACHED_ISSUES_FILE.exists():
        with open(CACHED_ISSUES_FILE, "r") as f:
            issue_object = json.load(f)
        if (datetime.now().timestamp() - issue_object["datetimestamp"]) < 60:
            return issue_object

    # Fetch fresh issues from GitHub
    issue_object = fetch_issues_from_github()

    # Cache issues to file
    with open(CACHED_ISSUES_FILE, "w") as f:
        json.dump(issue_object, f, indent=2, sort_keys=True)

    return issue_object


@bp.route("/")
def index():
    try:
        issue_object = fetch_issues()
        issues = issue_object["issues"]
        datetimestamp = issue_object["datetimestamp"]
    except Exception:
        return jsonify({"error": "Oops"}), 500

    return render_template(
        "issue-tracker/index.html",
        title="Issue tracker",
        issues=issues,
        datetimestamp=datetimestamp,
        repos=REPOS,
    )
