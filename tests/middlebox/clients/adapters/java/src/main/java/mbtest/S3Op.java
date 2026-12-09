package mbtest;

// s3op-java: aws-sdk-java-v2 (--sdk v2 sync Apache client, --sdk v2async async multipart client)
// and aws-sdk-java-v1 (--sdk v1). Same contract as the other adapters: one JSON line on stdout.

import com.amazonaws.ClientConfiguration;
import com.amazonaws.auth.AWSStaticCredentialsProvider;
import com.amazonaws.auth.BasicAWSCredentials;
import com.amazonaws.client.builder.AwsClientBuilder;
import com.amazonaws.services.s3.AmazonS3;
import com.amazonaws.services.s3.AmazonS3ClientBuilder;
import com.amazonaws.services.s3.model.AmazonS3Exception;
import com.amazonaws.services.s3.transfer.TransferManager;
import com.amazonaws.services.s3.transfer.TransferManagerBuilder;
import java.io.File;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.ResponseBytes;
import software.amazon.awssdk.core.async.AsyncRequestBody;
import software.amazon.awssdk.core.async.AsyncResponseTransformer;
import software.amazon.awssdk.core.checksums.RequestChecksumCalculation;
import software.amazon.awssdk.core.checksums.ResponseChecksumValidation;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.core.sync.ResponseTransformer;
import software.amazon.awssdk.http.apache.ApacheHttpClient;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3AsyncClient;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.*;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;

public class S3Op {
  static Map<String, String> a = new HashMap<>();

  static String arg(String k, String d) { return a.getOrDefault(k, d); }

  static String hex(byte[] b) throws Exception {
    StringBuilder s = new StringBuilder();
    for (byte x : MessageDigest.getInstance("SHA-256").digest(b)) s.append(String.format("%02x", x));
    return s.toString();
  }

  static String json(Object o) {
    if (o == null) return "null";
    if (o instanceof String s) {
      StringBuilder b = new StringBuilder("\"");
      for (char c : s.toCharArray()) {
        if (c == '"' || c == '\\') b.append('\\').append(c);
        else if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
        else b.append(c);
      }
      return b.append('"').toString();
    }
    if (o instanceof Number || o instanceof Boolean) return o.toString();
    if (o instanceof Map<?, ?> m) {
      List<String> p = new ArrayList<>();
      m.forEach((k, v) -> p.add(json(k.toString()) + ":" + json(v)));
      return "{" + String.join(",", p) + "}";
    }
    if (o instanceof List<?> l) {
      List<String> p = new ArrayList<>();
      l.forEach(v -> p.add(json(v)));
      return "[" + String.join(",", p) + "]";
    }
    return json(o.toString());
  }

  static Map<String, Object> res(boolean ok, int status, String code, Map<String, Object> extra) {
    Map<String, Object> r = new LinkedHashMap<>();
    r.put("ok", ok);
    r.put("status", status);
    r.put("code", code == null ? "" : code);
    r.put("extra", extra == null ? new LinkedHashMap<>() : extra);
    return r;
  }

  static Map<String, Object> ok() { return res(true, 200, "", null); }

  static Map<String, Object> extra(Object... kv) {
    Map<String, Object> m = new LinkedHashMap<>();
    for (int i = 0; i + 1 < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
    return m;
  }

  public static void main(String[] argv) {
    for (int i = 0; i + 1 < argv.length; i += 2) a.put(argv[i].replaceFirst("^--", ""), argv[i + 1]);
    Map<String, Object> r;
    try {
      String sdk = arg("sdk", "v2");
      r = sdk.equals("v1") ? runV1() : runV2(sdk.equals("v2async"));
    } catch (S3Exception e) {
      r = res(false, e.statusCode(), e.awsErrorDetails() == null ? "" : e.awsErrorDetails().errorCode(), extra("error", e.getMessage()));
    } catch (AmazonS3Exception e) {
      r = res(false, e.getStatusCode(), e.getErrorCode(), extra("error", e.getMessage()));
    } catch (Throwable e) {
      Throwable c = e.getCause();
      if (c instanceof S3Exception se) {
        r = res(false, se.statusCode(), se.awsErrorDetails() == null ? "" : se.awsErrorDetails().errorCode(), extra("error", se.getMessage()));
      } else {
        r = res(false, 0, "", extra("error", String.valueOf(e)));
      }
    }
    System.out.println(json(r));
    System.exit(Boolean.TRUE.equals(r.get("ok")) ? 0 : 1);
  }

  // ---------------------------------------------------------------- SDK v2
  static Map<String, Object> runV2(boolean async) throws Exception {
    var creds = StaticCredentialsProvider.create(AwsBasicCredentials.create(arg("access", ""), arg("secret", "")));
    boolean path = arg("addr", "path").equals("path");
    boolean required = arg("checksum", "default").equals("required");
    URI ep = URI.create(arg("endpoint", ""));
    Region region = Region.of(arg("region", "us-east-1"));
    String B = arg("bucket", null), K = arg("key", null), op = arg("op", "");
    if (async) {
      S3AsyncClient ac = S3AsyncClient.builder().endpointOverride(ep).region(region).credentialsProvider(creds)
          .forcePathStyle(path).multipartEnabled(true)
          .multipartConfiguration(c -> c.minimumPartSizeInBytes(Long.parseLong(arg("part-size", String.valueOf(8 << 20)))))
          .requestChecksumCalculation(required ? RequestChecksumCalculation.WHEN_REQUIRED : RequestChecksumCalculation.WHEN_SUPPORTED)
          .build();
      try (ac) {
        switch (op) {
          case "put", "upload" -> ac.putObject(b -> b.bucket(B).key(K), AsyncRequestBody.fromFile(Path.of(arg("file", "")))).join();
          case "get" -> {
            ResponseBytes<GetObjectResponse> o = ac.getObject(b -> b.bucket(B).key(K), AsyncResponseTransformer.toBytes()).join();
            byte[] d = o.asByteArray();
            if (a.containsKey("out")) Files.write(Path.of(a.get("out")), d);
            return res(true, 200, "", extra("len", d.length, "sha256", hex(d), "etag", o.response().eTag()));
          }
          default -> { return res(false, 0, "UnsupportedOp", extra("op", op)); }
        }
      }
      return ok();
    }
    S3Client c = S3Client.builder().endpointOverride(ep).region(region).credentialsProvider(creds)
        .httpClientBuilder(ApacheHttpClient.builder())
        .serviceConfiguration(S3Configuration.builder().pathStyleAccessEnabled(path).build())
        .requestChecksumCalculation(required ? RequestChecksumCalculation.WHEN_REQUIRED : RequestChecksumCalculation.WHEN_SUPPORTED)
        .responseChecksumValidation(required ? ResponseChecksumValidation.WHEN_REQUIRED : ResponseChecksumValidation.WHEN_SUPPORTED)
        .build();
    try (c) {
      switch (op) {
        case "list-buckets" -> {
          List<String> n = new ArrayList<>();
          c.listBuckets().buckets().forEach(b -> n.add(b.name()));
          return res(true, 200, "", extra("buckets", n));
        }
        case "create-bucket" -> c.createBucket(b -> b.bucket(B));
        case "head-bucket" -> c.headBucket(b -> b.bucket(B));
        case "put", "upload" -> c.putObject(b -> b.bucket(B).key(K), RequestBody.fromFile(new File(arg("file", ""))));
        case "get" -> {
          ResponseBytes<GetObjectResponse> o = c.getObject(b -> {
            b.bucket(B).key(K);
            if (a.containsKey("range")) b.range(a.get("range"));
          }, ResponseTransformer.toBytes());
          byte[] d = o.asByteArray();
          if (a.containsKey("out")) Files.write(Path.of(a.get("out")), d);
          return res(true, 200, "", extra("len", d.length, "sha256", hex(d), "etag", o.response().eTag()));
        }
        case "head" -> {
          HeadObjectResponse o = c.headObject(b -> b.bucket(B).key(K));
          return res(true, 200, "", extra("len", o.contentLength(), "etag", o.eTag()));
        }
        case "list" -> {
          List<String> ks = new ArrayList<>(), ps = new ArrayList<>();
          if (a.containsKey("v1")) {
            ListObjectsResponse o = c.listObjects(b -> b.bucket(B).prefix(a.get("prefix")).delimiter(a.get("delimiter")));
            o.contents().forEach(x -> ks.add(x.key()));
            o.commonPrefixes().forEach(x -> ps.add(x.prefix()));
          } else {
            c.listObjectsV2Paginator(b -> b.bucket(B).prefix(a.get("prefix")).delimiter(a.get("delimiter"))).forEach(p -> {
              p.contents().forEach(x -> ks.add(x.key()));
              p.commonPrefixes().forEach(x -> ps.add(x.prefix()));
            });
          }
          return res(true, 200, "", extra("keys", ks, "prefixes", ps));
        }
        case "copy" -> c.copyObject(b -> b.sourceBucket(B).sourceKey(a.get("src-key")).destinationBucket(B).destinationKey(K));
        case "delete" -> c.deleteObject(b -> b.bucket(B).key(K));
        case "delete-many" -> {
          List<ObjectIdentifier> ids = new ArrayList<>();
          for (String k : arg("keys", "").split(",")) ids.add(ObjectIdentifier.builder().key(k).build());
          DeleteObjectsResponse o = c.deleteObjects(b -> b.bucket(B).delete(d -> d.objects(ids)));
          return res(o.errors().isEmpty(), 200, "", extra("deleted", o.deleted().size(), "errors", o.errors().size()));
        }
        case "delete-bucket" -> c.deleteBucket(b -> b.bucket(B));
        case "presign-get", "presign-put" -> {
          try (S3Presigner p = S3Presigner.builder().endpointOverride(ep).region(region).credentialsProvider(creds)
              .serviceConfiguration(S3Configuration.builder().pathStyleAccessEnabled(path).build()).build()) {
            Duration ttl = Duration.ofSeconds(Long.parseLong(arg("expires", "300")));
            String url = op.equals("presign-get")
                ? p.presignGetObject(b -> b.signatureDuration(ttl).getObjectRequest(g -> g.bucket(B).key(K))).url().toString()
                : p.presignPutObject(b -> b.signatureDuration(ttl).putObjectRequest(g -> g.bucket(B).key(K))).url().toString();
            return res(true, 0, "", extra("url", url));
          }
        }
        default -> { return res(false, 0, "UnsupportedOp", extra("op", op)); }
      }
    }
    return ok();
  }

  // ---------------------------------------------------------------- SDK v1
  static Map<String, Object> runV1() throws Exception {
    AmazonS3 c = AmazonS3ClientBuilder.standard()
        .withEndpointConfiguration(new AwsClientBuilder.EndpointConfiguration(arg("endpoint", ""), arg("region", "us-east-1")))
        .withCredentials(new AWSStaticCredentialsProvider(new BasicAWSCredentials(arg("access", ""), arg("secret", ""))))
        .withPathStyleAccessEnabled(arg("addr", "path").equals("path"))
        .withClientConfiguration(new ClientConfiguration().withSignerOverride(
            arg("sig", "v4").equals("v2") ? "S3SignerType" : "AWSS3V4SignerType"))
        .build();
    String B = arg("bucket", null), K = arg("key", null), op = arg("op", "");
    switch (op) {
      case "list-buckets" -> {
        List<String> n = new ArrayList<>();
        c.listBuckets().forEach(b -> n.add(b.getName()));
        return res(true, 200, "", extra("buckets", n));
      }
      case "create-bucket" -> c.createBucket(B);
      case "head-bucket" -> c.headBucket(new com.amazonaws.services.s3.model.HeadBucketRequest(B));
      case "put" -> c.putObject(B, K, new File(arg("file", "")));
      case "upload" -> {
        TransferManager tm = TransferManagerBuilder.standard().withS3Client(c)
            .withMinimumUploadPartSize(Long.parseLong(arg("part-size", String.valueOf(5 << 20))))
            .withMultipartUploadThreshold(Long.parseLong(arg("part-size", String.valueOf(5 << 20)))).build();
        tm.upload(B, K, new File(arg("file", ""))).waitForCompletion();
        tm.shutdownNow(false);
      }
      case "get" -> {
        var rq = new com.amazonaws.services.s3.model.GetObjectRequest(B, K);
        if (a.containsKey("range")) {
          String[] p = a.get("range").replace("bytes=", "").split("-");
          rq.setRange(Long.parseLong(p[0]), Long.parseLong(p[1]));
        }
        try (var o = c.getObject(rq)) {
          byte[] d = o.getObjectContent().readAllBytes();
          if (a.containsKey("out")) Files.write(Path.of(a.get("out")), d);
          return res(true, 200, "", extra("len", d.length, "sha256", hex(d), "etag", o.getObjectMetadata().getETag()));
        }
      }
      case "head" -> {
        var m = c.getObjectMetadata(B, K);
        return res(true, 200, "", extra("len", m.getContentLength(), "etag", m.getETag()));
      }
      case "list" -> {
        List<String> ks = new ArrayList<>(), ps = new ArrayList<>();
        var rq = new com.amazonaws.services.s3.model.ListObjectsV2Request().withBucketName(B)
            .withPrefix(a.get("prefix")).withDelimiter(a.get("delimiter"));
        com.amazonaws.services.s3.model.ListObjectsV2Result o;
        do {
          o = c.listObjectsV2(rq);
          o.getObjectSummaries().forEach(x -> ks.add(x.getKey()));
          ps.addAll(o.getCommonPrefixes());
          rq.setContinuationToken(o.getNextContinuationToken());
        } while (o.isTruncated());
        return res(true, 200, "", extra("keys", ks, "prefixes", ps));
      }
      case "copy" -> c.copyObject(B, a.get("src-key"), B, K);
      case "delete" -> c.deleteObject(B, K);
      case "delete-many" -> {
        var o = c.deleteObjects(new com.amazonaws.services.s3.model.DeleteObjectsRequest(B).withKeys(arg("keys", "").split(",")));
        return res(true, 200, "", extra("deleted", o.getDeletedObjects().size(), "errors", 0));
      }
      case "delete-bucket" -> c.deleteBucket(B);
      default -> { return res(false, 0, "UnsupportedOp", extra("op", op)); }
    }
    return ok();
  }
}
