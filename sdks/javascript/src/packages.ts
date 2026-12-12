import type { BTCCodeClient } from './client.js'

export class PackagesResource {
  constructor(private readonly client: BTCCodeClient) {}

  search(q?: string, signal?: AbortSignal) {
    return this.client.searchPackages(q, signal)
  }

  versions(name: string, signal?: AbortSignal) {
    return this.client.packageVersions(name, signal)
  }

  install(
    projectId: number,
    input: { package: string; version?: string },
    signal?: AbortSignal,
  ) {
    return this.client.installPackage(
      projectId,
      { packageName: input.package, version: input.version },
      signal,
    )
  }

  job(jobId: number, signal?: AbortSignal) {
    return this.client.getPackageJob(jobId, signal)
  }

  list(projectId: number, signal?: AbortSignal) {
    return this.client.listProjectPackages(projectId, signal)
  }

  remove(projectId: number, packageName: string, signal?: AbortSignal) {
    return this.client.removePackage(projectId, packageName, signal)
  }
}
