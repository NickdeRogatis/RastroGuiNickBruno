import assert from 'node:assert/strict';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';
const [arquivo, json] = process.argv.slice(1);
const rows = JSON.parse(json);
const wb = await SpreadsheetFile.importXlsx(await FileBlob.load(arquivo));
const casos = wb.worksheets.getItem('Casos');
const comp = wb.worksheets.getItem('Comparacao');
// Move the sole known Miruna value to a row originally occupied by Strategi.
const miruna = casos.getRange('A7:AI7').values;
const strategi = casos.getRange('A16:AI16').values;
casos.getRange('A7:AI7').values = strategi;
casos.getRange('A16:AI16').values = miruna;
wb.recalculate();
assert.equal(comp.getRange(`B${rows.nvalores}`).values[0][0], 1);
assert.equal(comp.getRange(`C${rows.nvalores}`).values[0][0], 0);
for (const key of ['mediana', 'minimo', 'maximo']) {
  assert.equal(comp.getRange(`B${rows[key]}`).values[0][0], 1000);
  assert.ok([null, ''].includes(comp.getRange(`C${rows[key]}`).values[0][0]));
}
assert.equal(wb.worksheets.getItem('Perfis').getRange('E14').values[0][0], 1000);
