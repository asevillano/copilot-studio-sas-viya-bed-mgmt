import { DatabaseSync } from 'node:sqlite';
import { text } from 'node:stream/consumers';

const { path, query, limit, start } = JSON.parse(await text(process.stdin));
let result;
let db;
try {
  db = new DatabaseSync(path, { readOnly: true, allowExtension: false });
  db.exec('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF;');
  const statement = db.prepare(query);
  const rows = [];
  let index = 0;
  let hasMore = false;
  for (const row of statement.iterate()) {
    if (index++ < start) continue;
    if (rows.length === limit) { hasMore = true; break; }
    rows.push(row);
  }
  result = { rows, columns: statement.columns().map(c => c.name), has_more: hasMore };
} catch (error) {
  result = { error: error instanceof Error ? error.message : String(error) };
} finally {
  db?.close();
}
process.stdout.write(JSON.stringify(result));
