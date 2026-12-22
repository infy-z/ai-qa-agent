"""Crawl scope helpers (blueprint §5): allowed hosts + scope preview."""
from urllib.parse import urlparse


def host_of(url):
    return (urlparse(url or "").netloc or "").lower()


def allowed_hosts_for(url, extra=None):
    hosts = {host_of(url)}
    for h in extra or []:
        hosts.add(str(h).strip().lower().removeprefix("https://")
                  .removeprefix("http://").split("/")[0])
    return sorted(h for h in hosts if h)


def in_scope(url, allowed_hosts):
    return host_of(url) in set(allowed_hosts or [])


def scope_preview(url, preset, max_pages, max_links, allowed_hosts=None):
    hosts = allowed_hosts or allowed_hosts_for(url)
    return {
        "start_url": url, "preset": preset, "max_pages": max_pages,
        "max_links_checked": max_links, "allowed_hosts": hosts,
        "mode": "read-only (GET only, no form submission, no login)",
        "estimated_workload": f"homepage + up to {max_pages} inner "
                              f"page(s), up to {max_links} link check(s)",
    }
