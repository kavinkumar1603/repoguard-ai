const OWNER_REGEX = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/
const REPO_REGEX = /^[A-Za-z0-9_.-]{1,100}$/

export function validateGitHubRepoUrl(rawUrl: string): string | null {
  const cleaned = rawUrl.trim()
  if (!cleaned) {
    return 'Please enter a GitHub repository URL.'
  }
  if (/\s/.test(cleaned)) {
    return 'Repository URL must not contain whitespace.'
  }

  let parsed: URL
  try {
    parsed = new URL(cleaned)
  } catch {
    return 'Please enter a valid URL (e.g. https://github.com/owner/repo).'
  }

  if (parsed.protocol !== 'https:') {
    return 'Only HTTPS GitHub repository URLs are supported.'
  }
  if (parsed.username || parsed.password) {
    return 'Repository URL must not include credentials.'
  }
  if (parsed.port) {
    return 'Repository URL must not specify a custom port.'
  }
  if (parsed.hostname.toLowerCase() !== 'github.com') {
    return 'Only github.com repository URLs are supported.'
  }
  if (parsed.search || parsed.hash) {
    return 'Repository URL must not include query parameters or fragments.'
  }

  let path = parsed.pathname.replace(/\/+$/, '')
  if (path.endsWith('.git')) {
    path = path.slice(0, -4)
  }

  const segments = path.split('/').filter(Boolean)
  if (segments.length !== 2) {
    return 'URL must match https://github.com/<owner>/<repository>.'
  }

  const [owner, repo] = segments
  if (owner === '.' || owner === '..' || repo === '.' || repo === '..' || repo.includes('..')) {
    return 'Repository URL contains unsafe path segments.'
  }
  if (!OWNER_REGEX.test(owner)) {
    return 'Invalid GitHub repository owner name.'
  }
  if (!REPO_REGEX.test(repo)) {
    return 'Invalid GitHub repository name.'
  }

  return null
}
