import { useCallback, useEffect, useState } from 'react'

export default function useApiData(loader, refreshKey = 0) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState(null)

  const reload = useCallback(() => {
    setRevision((value) => value + 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()

    async function load() {
      try {
        const data = await loader(controller.signal)

        if (controller.signal.aborted) return

        setResult({
          loader,
          refreshKey,
          revision,
          data,
          error: '',
        })
      } catch (error) {
        if (controller.signal.aborted) return

        setResult((previous) => ({
          loader,
          refreshKey,
          revision,
          data:
            previous?.loader === loader
              ? previous.data
              : null,
          error: error.message || 'Request failed.',
        }))
      }
    }

    load()

    return () => controller.abort()
  }, [loader, refreshKey, revision])

  const sameResource = result?.loader === loader

  const current =
    sameResource &&
    result.refreshKey === refreshKey &&
    result.revision === revision

  return {
    data: sameResource ? result.data : null,
    loading: !current,
    error: current ? result.error : '',
    reload,
  }
}
