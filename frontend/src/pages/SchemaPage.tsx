import { SchemaExplorer } from '../features/schema/SchemaExplorer'

export default function SchemaPage() {
  return <div className="page">
    <header className="page-heading"><h1>Schema Explorer</h1>
      <p>Browse the ShopSphere tables, column definitions and business metrics.</p></header>
    <SchemaExplorer />
  </div>
}
