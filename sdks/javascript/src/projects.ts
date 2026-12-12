import type { BTCCodeClient } from './client.js'

export class ProjectsResource {
  constructor(private readonly client: BTCCodeClient) {}

  create(name: string, extra: Record<string, unknown> = {}, signal?: AbortSignal) {
    return this.client.createProject(name, extra, signal)
  }

  list(signal?: AbortSignal) {
    return this.client.listProjects(signal)
  }

  get(projectId: number, signal?: AbortSignal) {
    return this.client.getProject(projectId, signal)
  }

  update(projectId: number, fields: Record<string, unknown>, signal?: AbortSignal) {
    return this.client.updateProject(projectId, fields, signal)
  }

  delete(projectId: number, signal?: AbortSignal) {
    return this.client.deleteProject(projectId, signal)
  }
}
