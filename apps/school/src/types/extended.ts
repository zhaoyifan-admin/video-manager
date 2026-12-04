/** 智慧校园扩展模块的通用记录类型：后端 serialize_row 同时输出 snake/camel，这里用 camelCase。 */
export type RecordItem = Record<string, unknown> & {
  id: number
  [key: string]: unknown
}
