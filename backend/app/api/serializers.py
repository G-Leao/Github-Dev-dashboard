from app.models import GithubProfile, Repository


def iso(dt):
    return dt.isoformat() if dt else None


def profile_out(p: GithubProfile) -> dict:
    return {
        "id": p.id,
        "login": p.display_login,
        "name": p.name,
        "bio": p.bio,
        "avatar_url": p.avatar_url,
        "html_url": p.html_url,
        "company": p.company,
        "location": p.location,
        "blog": p.blog,
        "followers": p.followers,
        "following": p.following,
        "public_repos": p.public_repos,
        "created_at": iso(p.created_at_gh),
    }


def repo_out(r: Repository) -> dict:
    return {
        "id": r.id,
        "name": r.name,
        "full_name": r.full_name,
        "description": r.description,
        "language": r.language,
        "topics": r.topics or [],
        "stars": r.stars,
        "forks": r.forks,
        "open_issues": r.open_issues,
        "size_kb": r.size_kb,
        "is_fork": r.is_fork,
        "is_archived": r.is_archived,
        "homepage": r.homepage,
        "html_url": r.html_url,
        "created_at": iso(r.created_at_gh),
        "pushed_at": iso(r.pushed_at),
    }
