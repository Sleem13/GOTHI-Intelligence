import { useEffect, useState } from 'react'
import { explainError } from './api'

type Loader<T> = (signal: AbortSignal) => Promise<T>
type Result<T> = { loader: Loader<T>; revision: number } & ({ data: T; error?: never } | { error: string; data?: never })

export function useResource<T>(loader: Loader<T> | null) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState<Result<T>>()
  useEffect(() => {
    if (!loader) return
    const controller = new AbortController()
    void loader(controller.signal).then(
      data => { if (!controller.signal.aborted) setResult({ loader, revision, data }) },
      error => { if (!controller.signal.aborted) setResult({ loader, revision, error: explainError(error) }) },
    )
    return () => controller.abort()
  }, [loader, revision])

  const active = result && result.loader === loader && result.revision === revision ? result : undefined
  return { data: active?.data, error: active?.error, loading: Boolean(loader && !active),
    retry: () => setRevision(value => value + 1) }
}
