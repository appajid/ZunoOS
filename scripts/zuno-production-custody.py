#!/usr/bin/env python3
"""Commission and rehearse a ZunoOS production backup at an offline terminal."""
import argparse
from getpass import getpass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

ROLES = ('update', 'rescue', 'bootstrap')
KINDS = ('ca', 'leaf')
REQUIRED = {'ca.cnf', 'ca.key.pem', 'ca.pem', 'crl.pem', 'crlnumber', 'index',
            'leaf.csr', 'leaf.key.pem', 'leaf.pem', 'serial'}
AUXILIARY = {'index.attr', 'index.attr.old', 'index.old', 'crlnumber.old', 'serial.old'}
LIMIT = 16 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ssl(openssl, *args, data=b'', secret=None, secret_option='-passin'):
    command = [openssl, *map(str, args)]
    if secret is None:
        result = subprocess.run(command, input=data, capture_output=True)
    else:
        incoming, outgoing = os.pipe()
        try:
            with os.fdopen(outgoing, 'wb') as writer:
                writer.write((secret + '\n').encode())
            result = subprocess.run(command + [secret_option, f'fd:{incoming}'], input=data,
                                    pass_fds=(incoming,), capture_output=True)
        finally:
            os.close(incoming)
    if result.returncode:
        raise RuntimeError(f'OpenSSL {args[0]} failed. Check the selected input or local passphrase.')
    return result.stdout


def bounded(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Expected a regular file at {path}')
    with path.open('rb') as stream:
        content = stream.read(LIMIT + 1)
    if len(content) > LIMIT:
        raise ValueError(f'File is too large for this commissioning run: {path.name}')
    return content


def write_verified(path, data):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if bounded(path) != data:
        raise RuntimeError(f'Read-back differed for {path.name}')


def unlock(prompt, fresh=False):
    value = getpass(prompt)
    if not value or len(value.encode()) >= 1023 or '\x00' in value:
        raise ValueError('Invalid passphrase length or contents')
    if fresh and (len(value) < 16 or value != getpass('Confirm recovery identity passphrase: ')):
        raise ValueError('Use at least 16 characters and confirm the same passphrase')
    return value


def confirm(word):
    with open('/dev/tty'):
        pass
    if input(f'With the Mac offline, type {word} to continue: ') != word:
        raise ValueError('Offline ceremony confirmation was not entered')


def key_is_encrypted(content):
    return content.startswith(b'-----BEGIN ENCRYPTED PRIVATE KEY-----\n')


def certificate_pin(openssl, certificate):
    return digest(ssl(openssl, 'x509', '-outform', 'DER', data=certificate))


def certificate_key(openssl, certificate):
    public = ssl(openssl, 'x509', '-pubkey', '-noout', data=certificate)
    return ssl(openssl, 'pkey', '-pubin', '-outform', 'DER', data=public)


def validate_role_files(members, record, openssl):
    for relative in members:
        match = re.fullmatch(r'(update|rescue|bootstrap)/(.+)', relative)
        if match is None or (
            match[2] not in REQUIRED | AUXILIARY
            and not re.fullmatch(r'issued/[0-9A-Fa-f]{1,64}\.pem', match[2])
        ):
            raise ValueError(f'Unexpected archive member: {relative}')
    for role in ROLES:
        if not all(f'{role}/{name}' in members for name in REQUIRED):
            raise ValueError(f'Missing CA database or key material for {role}')
        if not any(name.startswith(role + '/issued/') for name in members):
            raise ValueError(f'Missing issued certificate inventory for {role}')
        for kind in KINDS:
            if not key_is_encrypted(members[f'{role}/{kind}.key.pem']):
                raise ValueError(f'Expected encrypted PKCS#8 for {role} {kind}')
            if certificate_pin(openssl, members[f'{role}/{kind}.pem']) != record[role][f'{kind}_der_sha256']:
                raise ValueError(f'{role} {kind} certificate differs from production enrollment')


def create_recipient(args):
    if args.identity.exists() or args.recipient.exists():
        raise ValueError('Choose new paths for the recovery identity and public certificate')
    confirm('CREATE-RECOVERY')
    secret = unlock('New passphrase for the independent recovery identity: ', fresh=True)
    private = ssl(args.openssl, 'genpkey', '-quiet', '-algorithm', 'RSA', '-pkeyopt',
                  'rsa_keygen_bits:4096', '-aes-256-cbc', secret=secret, secret_option='-pass')
    if not key_is_encrypted(private):
        raise RuntimeError('OpenSSL did not return an encrypted recovery identity')
    # OpenSSL reads the encrypted key from stdin. Its unlock uses an inherited pipe.
    certificate = ssl(args.openssl, 'req', '-new', '-x509', '-sha256', '-days', '3650',
                      '-key', '/dev/stdin', '-subj', '/CN=ZunoOS Managed Alpha Recovery Recipient',
                      '-addext', 'keyUsage=critical,keyEncipherment', data=private, secret=secret)
    args.identity.mkdir()
    write_verified(args.identity / 'recipient.key.pem', private)
    write_verified(args.identity / 'recipient.crt', certificate)
    write_verified(args.recipient, certificate)
    print('Record this recovery recipient SHA-256 separately:', certificate_pin(args.openssl, certificate))


def backup(args, request):
    if args.backup.exists() or args.record.exists():
        raise ValueError('Choose new paths for the ciphertext and public backup record')
    cert = bounded(args.recipient)
    fingerprint = certificate_pin(args.openssl, cert)
    if fingerprint != args.recipient_sha256:
        raise ValueError('The public recovery recipient differs from the fingerprint you recorded')
    confirm('BACKUP-ZUNOOS')
    members = {}
    for role in ROLES:
        original = args.custody / 'private' / role
        for path in original.iterdir():
            if path.name == 'issued' and path.is_dir() and not path.is_symlink():
                for child in path.iterdir():
                    members[f'{role}/issued/{child.name}'] = bounded(child)
            elif path.name in REQUIRED | AUXILIARY:
                members[f'{role}/{path.name}'] = bounded(path)
    validate_role_files(members, request['certificate_pins'], args.openssl)
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode='w', format=tarfile.USTAR_FORMAT) as out:
        for name, data in sorted(members.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode = len(data), 0o600
            out.addfile(member, io.BytesIO(data))
    private_archive = archive.getvalue()
    if len(private_archive) > LIMIT:
        raise ValueError('Archive exceeds the commissioning size limit')
    ciphertext = ssl(args.openssl, 'cms', '-encrypt', '-binary', '-aes-256-gcm',
                     '-outform', 'DER', args.recipient, data=private_archive)
    write_verified(args.backup, ciphertext)
    record = {'schema': 1, 'challenge': request['challenge'], 'backup_sha256': digest(ciphertext),
              'archive_sha256': digest(private_archive), 'recipient_der_sha256': fingerprint}
    write_verified(args.record, (json.dumps(record, sort_keys=True) + '\n').encode())
    print('Record this backup SHA-256 separately:', record['backup_sha256'])


def recover(args, request):
    if Path('/Volumes/Seagate').exists() or Path('/Volumes/ZunoOS Keys').exists():
        raise ValueError('Eject and physically unplug Seagate before the recovery test')
    if not os.statvfs(args.backup.parent).f_flag & os.ST_RDONLY:
        raise ValueError('Remount the backup drive read-only for this recovery test')
    if args.evidence.exists():
        raise ValueError('Choose a new folder for the public recovery evidence')
    record = json.loads(bounded(args.record))
    ciphertext = bounded(args.backup)
    if record['challenge'] != request['challenge'] or digest(ciphertext) != args.backup_sha256:
        raise ValueError('The backup or ceremony challenge does not match the values recorded earlier')
    if record['backup_sha256'] != args.backup_sha256:
        raise ValueError('The public backup record differs from the recorded digest')
    cert = args.identity / 'recipient.crt'
    if certificate_pin(args.openssl, bounded(cert)) != record['recipient_der_sha256']:
        raise ValueError('The mounted recovery identity differs from the backup recipient')
    confirm('RECOVER-ZUNOOS')
    secret = unlock('Passphrase for the independent recovery identity: ')
    decrypt = ('cms', '-decrypt', '-binary', '-inform', 'DER', '-recip', cert,
               '-inkey', args.identity / 'recipient.key.pem')
    restored = ssl(args.openssl, *decrypt, data=ciphertext, secret=secret)
    if digest(restored) != record['archive_sha256']:
        raise RuntimeError('Recovered archive digest differs from the record')
    tampered = ciphertext[:-1] + bytes((ciphertext[-1] ^ 1,))
    try:
        ssl(args.openssl, *decrypt, data=tampered, secret=secret)
    except RuntimeError:
        pass
    else:
        raise RuntimeError('The altered ciphertext was unexpectedly accepted')
    del secret
    members = {}
    with tarfile.open(fileobj=io.BytesIO(restored), mode='r:') as archive:
        for member in archive:
            if not member.isfile() or member.name in members or member.size > LIMIT:
                raise ValueError('Archive contains an invalid or repeated member')
            # Read fixed regular entries into memory. Never extract the archive.
            with archive.extractfile(member) as stream:
                members[member.name] = stream.read()
    validate_role_files(members, request['certificate_pins'], args.openssl)
    leaves = {}
    for role in ROLES:
        for kind in KINDS:
            secret = unlock(f'Existing passphrase for {role} {kind}: ')
            public = ssl(args.openssl, 'pkey', '-pubout', '-outform', 'DER',
                         data=members[f'{role}/{kind}.key.pem'], secret=secret)
            if public != certificate_key(args.openssl, members[f'{role}/{kind}.pem']):
                raise ValueError(f'Recovered {role} {kind} key differs from its enrolled certificate')
            if kind == 'leaf':
                leaves[role] = secret
            del secret
    result = {'schema': 1, 'challenge': request['challenge'], 'backup_sha256': args.backup_sha256,
              'archive_sha256': record['archive_sha256'], 'recipient_der_sha256': record['recipient_der_sha256'],
              'enrolled_keys_matched': [f'{role}/{kind}' for role in ROLES for kind in KINDS],
              'tampered_ciphertext_refused': True, 'backup_read_only': True,
              'original_signer_disconnected_attested': True, 'physical_arm64': 'pending'}
    args.evidence.mkdir()
    result_path = args.evidence / 'recovery-receipt.json'
    write_verified(result_path, (json.dumps(result, sort_keys=True) + '\n').encode())
    for role in ROLES:
        proof = ssl(args.openssl, 'cms', '-sign', '-binary', '-nocerts', '-md', 'sha256',
                    '-in', result_path, '-signer', args.kit / role / 'leaf.pem',
                    '-inkey', '/dev/stdin', '-outform', 'DER',
                    data=members[f'{role}/leaf.key.pem'], secret=leaves.pop(role))
        write_verified(args.evidence / f'{role}-recovery.cms', proof)
    print('Public recovery receipt and three signatures saved in', args.evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--openssl', default='/opt/homebrew/opt/openssl@3/bin/openssl')
    parser.add_argument('--kit', type=Path, default=Path(__file__).resolve().parent)
    actions = parser.add_subparsers(dest='action', required=True)
    options = {
        'recipient': ('identity', 'recipient'),
        'backup': ('custody', 'recipient', 'backup', 'record'),
        'recover': ('identity', 'backup', 'record', 'evidence'),
    }
    for action, names in options.items():
        command = actions.add_parser(action)
        for name in names:
            command.add_argument(f'--{name}', type=Path, required=True)
        if action == 'backup':
            command.add_argument('--recipient-sha256', required=True)
        if action == 'recover':
            command.add_argument('--backup-sha256', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == 'recipient':
            create_recipient(args)
            return
        request = json.loads(bounded(args.kit / 'request.json'))
        if args.action == 'backup':
            backup(args, request)
        else:
            recover(args, request)
    except (KeyError, OSError, RuntimeError, ValueError, tarfile.TarError) as error:
        parser.exit(2, f'ZunoOS custody check stopped: {error}\n')


if __name__ == '__main__':
    main()
