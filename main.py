import zlib,base64,gzip
import argparse
from cryptography.fernet import Fernet

def encrypt(data: bytes) -> tuple[bytes, bytes]:
    key = Fernet.generate_key()
    return key, Fernet(key).encrypt(data)

def obfuscate(plaintext: str, layers: int) -> tuple[list[bytes], bytes]:
    keys = []
    data = plaintext.encode()
    for _ in range(layers):
        key = Fernet.generate_key()
        token = Fernet(key).encrypt(data)
        raw = base64.urlsafe_b64decode(token)  
        keys.append(key)
        data = base64.b64encode(raw)           
        data = zlib.compress(data)
        data = gzip.compress(data)
    return keys, data

def build_decoder(keys: list[bytes], layers: int, payload_b64: str) -> str:
    keys_b64 = [k.decode() for k in reversed(keys)]
    keys_str = ', '.join(f'"{k}"' for k in keys_b64)

    return (
        f'$keys=@({keys_str});'
        f'$d=[Convert]::FromBase64String("{payload_b64}");'
        f'for($i=0;$i -lt {layers};$i++){{'
        '$ms=[System.IO.MemoryStream]::new($d);$gz=[System.IO.Compression.GzipStream]::new($ms,[System.IO.Compression.CompressionMode]::Decompress);$o=[System.IO.MemoryStream]::new();$gz.CopyTo($o);$d=$o.ToArray();'
        '$d=$d[2..($d.Length-5)];$ms2=[System.IO.MemoryStream]::new($d);$zl=[System.IO.Compression.DeflateStream]::new($ms2,[System.IO.Compression.CompressionMode]::Decompress);$o2=[System.IO.MemoryStream]::new();$zl.CopyTo($o2);$d=$o2.ToArray();'
        '$d=[Convert]::FromBase64String([Text.Encoding]::UTF8.GetString($d));'
        '$k=[Convert]::FromBase64String($keys[$i].Replace(\'-\',\'+\').Replace(\'_\',\'/\'));'
        '$a=[System.Security.Cryptography.Aes]::Create();$a.Key=$k[16..31];$a.IV=$d[9..24];$a.Mode=\'CBC\';$a.Padding=\'PKCS7\';'
        '$d=$a.CreateDecryptor().TransformFinalBlock($d[25..($d.Length-33)],0,$d.Length-57)'
        '};[Text.Encoding]::UTF8.GetString($d)|iex'
    )
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="A PowerShell obfuscator that applies multiple layers of encryption and compression to a given script."
    )
    parser.add_argument("script", help="Path to the PowerShell script to obfuscate.")
    parser.add_argument("-l", "--layers", type=int, default=3, help="Number of obfuscation layers to apply (default: 3).")
    parser.add_argument("-o", "--output", help="Path to save the obfuscated script (default: obfuscated.ps1).", default="obfuscated.ps1")
    args = parser.parse_args()
    with open(args.script, "r") as f:
        plaintext = f.read()

    keys, payload = obfuscate(plaintext, args.layers)
    payload_b64 = base64.b64encode(payload).decode()
    decoder = build_decoder(keys, args.layers, payload_b64)
    with open(args.output, "w") as f:
        f.write(decoder)
    print(f"Obfuscated script saved to {args.output}")