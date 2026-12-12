/**
 * Force same-origin Monaco. Default @monaco-editor/react loads jsDelivr CDN,
 * which staging CSP (script-src 'self') blocks → "Loading editor…".
 *
 * Must run before any <Editor /> mount (imported from main.jsx).
 */
import { loader } from '@monaco-editor/react'

loader.config({
  paths: {
    vs: '/monaco/vs',
  },
})

// Eager init so a late/lazy Editor cannot race back to the CDN default path.
loader.init().catch(() => {
  // Editor mount will retry; avoid unhandled rejection on cancelled loads.
})
