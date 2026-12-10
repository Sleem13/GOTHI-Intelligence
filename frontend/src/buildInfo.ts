declare const __GOTHI_APP_VERSION__: string | undefined
declare const __GOTHI_API_CONTRACT__: string | undefined
declare const __GOTHI_GIT_BRANCH__: string | undefined
declare const __GOTHI_GIT_COMMIT__: string | undefined
declare const __GOTHI_GIT_COMMIT_SHORT__: string | undefined
declare const __GOTHI_BUILD_TIMESTAMP__: string | undefined
declare const __GOTHI_FRONTEND_BUILD_ID__: string | undefined

export interface FrontendBuildIdentity {
  appVersion: string
  apiContractVersion: string
  gitBranch: string
  gitCommit: string
  gitCommitShort: string
  buildTimestamp: string
  frontendBuildId: string
}

export interface BackendBuildIdentity {
  app_version: string
  api_contract_version: string
  schema_version: number
  storage_backend: string
  git_branch: string
  git_commit: string
  git_commit_short: string
  git_available: boolean
  build_timestamp: string
  backend_runtime_id: string
  data_classification: string
}

export type CompatibilityState = 'compatible' | 'mismatch' | 'unverified'

export interface CompatibilityReport {
  state: CompatibilityState
  reasonAr: string
  reasonEn: string
}

export const FRONTEND_BUILD_INFO: FrontendBuildIdentity = {
  appVersion: typeof __GOTHI_APP_VERSION__ === 'string' ? __GOTHI_APP_VERSION__ : '2.0.0-phase-c1',
  apiContractVersion: typeof __GOTHI_API_CONTRACT__ === 'string' ? __GOTHI_API_CONTRACT__ : 'v1+v2',
  gitBranch: typeof __GOTHI_GIT_BRANCH__ === 'string' ? __GOTHI_GIT_BRANCH__ : 'unavailable',
  gitCommit: typeof __GOTHI_GIT_COMMIT__ === 'string' ? __GOTHI_GIT_COMMIT__ : 'unavailable',
  gitCommitShort: typeof __GOTHI_GIT_COMMIT_SHORT__ === 'string' ? __GOTHI_GIT_COMMIT_SHORT__ : 'unavailable',
  buildTimestamp: typeof __GOTHI_BUILD_TIMESTAMP__ === 'string' ? __GOTHI_BUILD_TIMESTAMP__ : 'unavailable',
  frontendBuildId: typeof __GOTHI_FRONTEND_BUILD_ID__ === 'string' ? __GOTHI_FRONTEND_BUILD_ID__ : 'unavailable',
}

export function evaluateCompatibility(
  frontend: FrontendBuildIdentity,
  backend: BackendBuildIdentity | null,
): CompatibilityReport {
  if (!backend) {
    return {
      state: 'unverified',
      reasonAr: 'تعذر التحقق من هوية الخادم الخلفي حالياً.',
      reasonEn: 'Backend runtime identity could not be verified.',
    }
  }
  if (frontend.apiContractVersion !== backend.api_contract_version) {
    return {
      state: 'mismatch',
      reasonAr: `اختلاف عقد الواجهة البرمجية بين الواجهة (${frontend.apiContractVersion}) والخادم (${backend.api_contract_version}).`,
      reasonEn: `API contract mismatch between frontend (${frontend.apiContractVersion}) and backend (${backend.api_contract_version}).`,
    }
  }
  if (frontend.gitCommit === 'unavailable' || backend.git_commit === 'unavailable') {
    return {
      state: 'unverified',
      reasonAr: 'بيانات Git غير متاحة لأحد الطرفين؛ عقد الواجهة البرمجية متطابق.',
      reasonEn: 'Git metadata unavailable on one side; API contract matches.',
    }
  }
  if (frontend.gitCommit !== backend.git_commit) {
    return {
      state: 'mismatch',
      reasonAr: `الواجهة مبنية على (${frontend.gitCommitShort}) بينما يعمل الخادم على (${backend.git_commit_short}). أعد التشغيل من نفس مساحة العمل.`,
      reasonEn: `Frontend built on (${frontend.gitCommitShort}) while backend runs (${backend.git_commit_short}). Restart from the same workspace.`,
    }
  }
  return {
    state: 'compatible',
    reasonAr: `الواجهة والخادم متطابقان تماماً على الإصدار ${frontend.gitCommitShort}.`,
    reasonEn: `Frontend and backend match identically on commit ${frontend.gitCommitShort}.`,
  }
}

export async function fetchBackendVersion(signal?: AbortSignal): Promise<BackendBuildIdentity | null> {
  try {
    const res = await fetch('/v1/version', { credentials: 'same-origin', signal })
    if (!res.ok) return null
    return (await res.json()) as BackendBuildIdentity
  } catch {
    return null
  }
}
