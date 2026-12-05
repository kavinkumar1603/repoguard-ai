import { useEffect, useState } from 'react'
import {
  exportTaskPackage,
  fetchTaskPackage,
  getPackageDownloadUrl,
} from '../api/packages'
import { ApiError } from '../api/repositories'
import type { BenchmarkPackage } from '../types/benchmarkPackage'

interface BenchmarkPackagePanelProps {
  taskDbId: number
}

export function BenchmarkPackagePanel({ taskDbId }: BenchmarkPackagePanelProps) {
  const [pkg, setPkg] = useState<BenchmarkPackage | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isExporting, setIsExporting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchTaskPackage(taskDbId)
        if (!cancelled) {
          setPkg(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load benchmark package.',
          )
        }
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [taskDbId])

  async function handleExport() {
    setIsExporting(true)
    setError(null)
    try {
      const exported = await exportTaskPackage(taskDbId)
      setPkg(exported)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to export benchmark package.',
      )
    } finally {
      setIsExporting(false)
    }
  }

  return (
    <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/80 p-4 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h4 className="text-sm font-semibold text-slate-100">
            Benchmark Task Package
          </h4>
          <p className="text-slate-400">
            Reproducible ZIP archive separating{' '}
            <code className="text-indigo-300">agent_visible/</code> from{' '}
            <code className="text-amber-300">evaluation_hidden/</code>.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {pkg && (
            <a
              href={getPackageDownloadUrl(pkg.id)}
              download={`${pkg.package_code}.zip`}
              className="rounded-md bg-emerald-600 px-3 py-1.5 font-semibold text-white transition hover:bg-emerald-500"
            >
              Download ZIP
            </a>
          )}
          <button
            type="button"
            onClick={() => void handleExport()}
            disabled={isExporting}
            className="rounded-md border border-indigo-500/40 bg-indigo-500/15 px-3 py-1.5 font-semibold text-indigo-200 transition hover:bg-indigo-500/25 disabled:opacity-40"
          >
            {isExporting
              ? 'Packaging & Verifying...'
              : pkg
                ? 'Re-export Package'
                : 'Export Benchmark Package'}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-rose-300"
        >
          {error}
        </div>
      )}

      {isLoading ? (
        <p className="text-slate-400">Checking exported package...</p>
      ) : !pkg ? (
        <p className="text-slate-400">
          Approve both the Reference Implementation and Automated Test Suite to
          export a reproducible benchmark package.
        </p>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-3 font-mono text-slate-300">
            <span>Code: {pkg.package_code}</span>
            <span>SHA-256: {pkg.archive_sha256.slice(0, 16)}...</span>
            <span
              className={
                pkg.validation_passed ? 'text-emerald-300' : 'text-rose-300'
              }
            >
              Validation: {pkg.validation_passed ? 'Passed' : 'Failed'}
            </span>
            <span
              className={
                pkg.independent_execution_verified
                  ? 'text-emerald-300'
                  : 'text-amber-300'
              }
            >
              Independent Exec:{' '}
              {pkg.independent_execution_verified ? 'Verified' : 'Unverified'}
            </span>
          </div>

          <details className="rounded border border-slate-800 bg-slate-900 p-2">
            <summary className="cursor-pointer font-medium text-slate-200">
              Package Validation Report
            </summary>
            <pre className="mt-2 max-h-56 overflow-auto font-mono text-[11px] text-slate-300">
              {JSON.stringify(pkg.validation_report, null, 2)}
            </pre>
          </details>
        </div>
      )}
    </div>
  )
}
