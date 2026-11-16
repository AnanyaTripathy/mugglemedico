// The part of KaTeX used at build time; the package ships no types.
declare module "katex" {
  interface RenderOptions {
    throwOnError?: boolean
    output?: "html" | "mathml" | "htmlAndMathml"
    displayMode?: boolean
  }
  const katex: {
    renderToString(tex: string, options?: RenderOptions): string
  }
  export default katex
}
