// Ensure that the public page is built from the matching release, even offline.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = file => fs.readFileSync(path.join(__dirname,file),'utf8');
const source = JSON.parse(read('nyiso/revision.json'));
const payload = source.primary.policies;
const script = read('showcase/new-york-cost.js');
const markup = read('showcase/transfer.html');
assert.deepEqual(JSON.parse(script.split('const data = ')[1].split(';')[0]),payload);
assert.equal(markup.split('id="new-york-cost"').length,2);
assert.ok(markup.includes('src="new-york-cost.js"'));
assert.ok(fs.existsSync(path.join(__dirname,'nyiso/REVISION.md')));
