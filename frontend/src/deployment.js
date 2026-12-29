const deploymentMode =
  import.meta.env?.VITE_FORENRECOVER_MODE ?? 'local'

if (!['local', 'cloud-demo'].includes(deploymentMode)) {
  throw new Error('Invalid frontend deployment mode')
}

export const IS_CLOUD_DEMO =
  deploymentMode === 'cloud-demo'

export const ENVIRONMENT_LABEL = IS_CLOUD_DEMO
  ? 'Cloud demo - read-only synthetic data'
  : 'Local research laboratory'
