'use strict';
// Receives synthetic/authorized crypto material through stdin only. No file,
// process, network, key discovery or dependency installation capabilities.
const crypto = require('node:crypto');
let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', chunk => {
  input += chunk;
  if (input.length > 2 * 1024 * 1024) process.exit(1);
});
process.stdin.on('end', () => {
  try {
    const data = JSON.parse(input);
    const decode = name => Buffer.from(data[name], 'base64');
    const decipher = crypto.createDecipheriv('aes-256-gcm', decode('key'), decode('nonce'));
    decipher.setAAD(decode('aad'));
    decipher.setAuthTag(decode('tag'));
    const plaintext = Buffer.concat([decipher.update(decode('ciphertext')), decipher.final()]).toString('utf8');
    process.stdout.write(JSON.stringify({plaintext}));
  } catch (_) {
    process.stderr.write('解密或认证校验失败。\n');
    process.exitCode = 1;
  }
});
