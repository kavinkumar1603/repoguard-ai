import { type FormEvent, useState } from 'react'
import { validateGitHubRepoUrl } from '../utils/githubUrl'

interface ConnectRepositoryFormProps {
  onConnect: (url: string) => Promise<void>
  isSubmitting: boolean
  serverError: string | null
  onClearError: () => void
}

export function ConnectRepositoryForm({
  onConnect,
  isSubmitting,
  serverError,
  onClearError,
}: ConnectRepositoryFormProps) {
  const [url, setUrl] = useState('')
  const [validationError, setValidationError] = useState<string | null>(null)

  const displayError = validationError || serverError

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const error = validateGitHubRepoUrl(url)
    if (error) {
      setValidationError(error)
      return
    }
    setValidationError(null)
    await onConnect(url.trim())
    setUrl('')
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 shadow-lg space-y-4"
    >
      <div>
        <h2 className="text-lg font-semibold text-white">
          Connect Public GitHub Repository
        </h2>
        <p className="mt-1 text-sm text-slate-400">
          Enter a public HTTPS GitHub repository URL to clone it into the
          RepoGuard AI workspace and record its baseline commit.
        </p>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          type="url"
          value={url}
          onChange={(e) => {
            setUrl(e.target.value)
            if (validationError) setValidationError(null)
            if (serverError) onClearError()
          }}
          placeholder="https://github.com/owner/repository"
          disabled={isSubmitting}
          aria-label="GitHub repository URL"
          className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={isSubmitting}
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSubmitting ? 'Connecting...' : 'Connect Repository'}
        </button>
      </div>

      {displayError && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300"
        >
          {displayError}
        </div>
      )}
    </form>
  )
}
