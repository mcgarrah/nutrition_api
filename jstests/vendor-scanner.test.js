// Exercise the shipped browser decoder rather than a mock or the npm copy.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function browserLibrary() {
  const context = vm.createContext({ console });
  const file = path.join(__dirname, '../deploy/site/app/vendor/zxing.min.js');
  vm.runInContext(fs.readFileSync(file, 'utf8'), context);
  return context.ZXing;
}

test('shipped browser bundle decodes a fixed EAN-13 barcode', () => {
  const z = browserLibrary();
  // EAN-13 4006381333931, including quiet zones and start/middle/end guards.
  const bits = '000000000000' + '101'
    + '0001101' + '0100111' + '0101111' + '0111101' + '0001001' + '0110011'
    + '01010'
    + '1000010' + '1000010' + '1000010' + '1110100' + '1000010' + '1100110'
    + '101' + '000000000000';
  const row = new z.BitArray(bits.length);
  for (let i = 0; i < bits.length; i++) if (bits[i] === '1') row.set(i);
  const result = new z.EAN13Reader().decodeRow(0, row);
  assert.equal(result.getText(), '4006381333931');
  assert.equal(result.getBarcodeFormat(), z.BarcodeFormat.EAN_13);
});

test('shipped decoder retains the browser camera API used by the app', () => {
  const z = browserLibrary();
  const reader = new z.BrowserMultiFormatReader();
  assert.equal(typeof reader.decodeFromStream, 'function');
  assert.equal(typeof reader.reset, 'function');
});
