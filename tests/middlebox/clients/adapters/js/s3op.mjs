// s3op-js: aws-sdk-js-v3 adapter. Same contract as the other adapters (JSON line on stdout).
// --body stream sends a Readable without a length (JS v3 default wire mode: TE chunked +
// STREAMING-UNSIGNED-PAYLOAD-TRAILER), --body buffer sends a Buffer (hex/CRC32 header).
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, createReadStream } from "node:fs";
import { parseArgs } from "node:util";
import {
  S3Client, ListBucketsCommand, CreateBucketCommand, HeadBucketCommand, PutObjectCommand, GetObjectCommand,
  HeadObjectCommand, ListObjectsV2Command, ListObjectsCommand, CopyObjectCommand, DeleteObjectCommand,
  DeleteObjectsCommand, DeleteBucketCommand,
} from "@aws-sdk/client-s3";
import { Upload } from "@aws-sdk/lib-storage";
import { getSignedUrl } from "@aws-sdk/s3-request-presigner";

const { values: a } = parseArgs({
  options: {
    op: { type: "string" }, endpoint: { type: "string" }, region: { type: "string", default: "us-east-1" },
    access: { type: "string" }, secret: { type: "string" }, bucket: { type: "string" }, key: { type: "string" },
    "src-key": { type: "string" }, keys: { type: "string" }, file: { type: "string" }, out: { type: "string" },
    addr: { type: "string", default: "path" }, checksum: { type: "string", default: "default" },
    "part-size": { type: "string", default: String(5 * 1024 * 1024) }, range: { type: "string" },
    prefix: { type: "string" }, delimiter: { type: "string" }, v1: { type: "boolean", default: false },
    body: { type: "string", default: "stream" }, expires: { type: "string", default: "300" },
    sdk: { type: "string" }, insecure: { type: "boolean", default: false },
  },
});

const emit = (r) => { process.stdout.write(JSON.stringify({ extra: {}, ...r }) + "\n"); };
const sha = (b) => createHash("sha256").update(b).digest("hex");
const fail = (e) => ({
  ok: false, status: e?.$metadata?.httpStatusCode ?? 0, code: e?.Code ?? e?.name ?? "",
  extra: { error: String(e?.message ?? e) },
});

const client = new S3Client({
  endpoint: a.endpoint, region: a.region, forcePathStyle: a.addr === "path",
  credentials: { accessKeyId: a.access, secretAccessKey: a.secret },
  ...(a.checksum === "required" ? { requestChecksumCalculation: "WHEN_REQUIRED", responseChecksumValidation: "WHEN_REQUIRED" } : {}),
});

const body = () => (a.body === "stream" ? createReadStream(a.file) : readFileSync(a.file));

async function run() {
  const B = a.bucket, K = a.key;
  switch (a.op) {
    case "list-buckets": {
      const o = await client.send(new ListBucketsCommand({}));
      return { ok: true, status: 200, extra: { buckets: (o.Buckets ?? []).map((b) => b.Name) } };
    }
    case "create-bucket": await client.send(new CreateBucketCommand({ Bucket: B })); break;
    case "head-bucket": await client.send(new HeadBucketCommand({ Bucket: B })); break;
    case "put": await client.send(new PutObjectCommand({ Bucket: B, Key: K, Body: body() })); break;
    case "upload": {
      const up = new Upload({ client, params: { Bucket: B, Key: K, Body: body() }, partSize: Number(a["part-size"]), queueSize: 4 });
      await up.done();
      break;
    }
    case "get": {
      const o = await client.send(new GetObjectCommand({ Bucket: B, Key: K, ...(a.range ? { Range: a.range } : {}) }));
      const b = Buffer.from(await o.Body.transformToByteArray());
      if (a.out) writeFileSync(a.out, b);
      return { ok: true, status: 200, extra: { len: b.length, sha256: sha(b), etag: o.ETag } };
    }
    case "head": {
      const o = await client.send(new HeadObjectCommand({ Bucket: B, Key: K }));
      return { ok: true, status: 200, extra: { len: o.ContentLength, etag: o.ETag } };
    }
    case "list": {
      const keys = [], prefixes = [];
      if (a.v1) {
        const o = await client.send(new ListObjectsCommand({ Bucket: B, Prefix: a.prefix, Delimiter: a.delimiter }));
        (o.Contents ?? []).forEach((x) => keys.push(x.Key));
        (o.CommonPrefixes ?? []).forEach((x) => prefixes.push(x.Prefix));
      } else {
        let token;
        do {
          const o = await client.send(new ListObjectsV2Command({ Bucket: B, Prefix: a.prefix, Delimiter: a.delimiter, ContinuationToken: token }));
          (o.Contents ?? []).forEach((x) => keys.push(x.Key));
          (o.CommonPrefixes ?? []).forEach((x) => prefixes.push(x.Prefix));
          token = o.IsTruncated ? o.NextContinuationToken : undefined;
        } while (token);
      }
      return { ok: true, status: 200, extra: { keys, prefixes } };
    }
    case "copy":
      await client.send(new CopyObjectCommand({ Bucket: B, Key: K, CopySource: `${B}/${encodeURIComponent(a["src-key"])}` }));
      break;
    case "delete": await client.send(new DeleteObjectCommand({ Bucket: B, Key: K })); break;
    case "delete-many": {
      const o = await client.send(new DeleteObjectsCommand({ Bucket: B, Delete: { Objects: a.keys.split(",").map((k) => ({ Key: k })) } }));
      return { ok: !(o.Errors ?? []).length, status: 200, extra: { deleted: (o.Deleted ?? []).length, errors: (o.Errors ?? []).length } };
    }
    case "delete-bucket": await client.send(new DeleteBucketCommand({ Bucket: B })); break;
    case "presign-get":
    case "presign-put": {
      const cmd = a.op === "presign-get" ? new GetObjectCommand({ Bucket: B, Key: K }) : new PutObjectCommand({ Bucket: B, Key: K });
      return { ok: true, extra: { url: await getSignedUrl(client, cmd, { expiresIn: Number(a.expires) }) } };
    }
    default: return { ok: false, code: "UnsupportedOp", extra: { op: a.op } };
  }
  return { ok: true, status: 200 };
}

try {
  const r = await run();
  emit(r);
  process.exit(r.ok ? 0 : 1);
} catch (e) {
  emit(fail(e));
  process.exit(1);
}
