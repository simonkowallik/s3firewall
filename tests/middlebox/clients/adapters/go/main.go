// s3op-go: one adapter binary for aws-sdk-go-v2 (--sdk aws) and minio-go (--sdk minio).
// Contract (shared by every adapter): one operation per run, JSON result on stdout:
//   {"ok": bool, "status": int, "code": "S3ErrorCode", "extra": {...}}
package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	awshttp "github.com/aws/aws-sdk-go-v2/aws/transport/http"
	awsconfig "github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/credentials"
	"github.com/aws/aws-sdk-go-v2/feature/s3/manager"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	s3types "github.com/aws/aws-sdk-go-v2/service/s3/types"
	"github.com/aws/smithy-go"
	smithyhttp "github.com/aws/smithy-go/transport/http"
	"github.com/minio/minio-go/v7"
	mcreds "github.com/minio/minio-go/v7/pkg/credentials"
)

type result struct {
	OK     bool                   `json:"ok"`
	Status int                    `json:"status"`
	Code   string                 `json:"code"`
	Extra  map[string]interface{} `json:"extra"`
}

var (
	sdk       = flag.String("sdk", "aws", "aws|minio")
	op        = flag.String("op", "", "operation")
	endpoint  = flag.String("endpoint", "", "http(s)://host:port")
	region    = flag.String("region", "us-east-1", "")
	access    = flag.String("access", "", "")
	secret    = flag.String("secret", "", "")
	bucket    = flag.String("bucket", "", "")
	key       = flag.String("key", "", "")
	srcKey    = flag.String("src-key", "", "")
	keys      = flag.String("keys", "", "comma separated (delete-many)")
	file      = flag.String("file", "", "input file")
	out       = flag.String("out", "", "output file")
	addr      = flag.String("addr", "path", "path|virtual")
	checksum  = flag.String("checksum", "default", "default|required")
	sig       = flag.String("sig", "v4", "v4|v2 (minio only)")
	partSize  = flag.Int64("part-size", 5<<20, "multipart part size")
	rng       = flag.String("range", "", "bytes=a-b")
	prefix    = flag.String("prefix", "", "")
	delimiter = flag.String("delimiter", "", "")
	v1        = flag.Bool("v1", false, "ListObjects V1")
	trailing  = flag.Bool("trailing", false, "minio-go TrailingHeaders (checksum trailer)")
	insecure  = flag.Bool("insecure", false, "skip TLS verification")
	expires   = flag.Int("expires", 300, "presign seconds")
)

func emit(r result) {
	if r.Extra == nil {
		r.Extra = map[string]interface{}{}
	}
	b, _ := json.Marshal(r)
	fmt.Println(string(b))
}

func fail(err error) result {
	r := result{OK: false, Extra: map[string]interface{}{"error": err.Error()}}
	var re *smithyhttp.ResponseError
	if errors.As(err, &re) {
		r.Status = re.HTTPStatusCode()
	}
	var ae smithy.APIError
	if errors.As(err, &ae) {
		r.Code = ae.ErrorCode()
	}
	var me minio.ErrorResponse
	if errors.As(err, &me) {
		r.Status, r.Code = me.StatusCode, me.Code
	} else if mr := minio.ToErrorResponse(err); mr.Code != "" {
		r.Status, r.Code = mr.StatusCode, mr.Code
	}
	return r
}

func digest(b []byte) string { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }

func readFile() []byte {
	if *file == "" {
		return nil
	}
	b, err := os.ReadFile(*file)
	if err != nil {
		emit(fail(err))
		os.Exit(2)
	}
	return b
}

func writeOut(b []byte) {
	if *out != "" {
		_ = os.WriteFile(*out, b, 0o644)
	}
}

func httpClient() *http.Client {
	tr := http.DefaultTransport.(*http.Transport).Clone()
	tr.Proxy = nil // talk to the lab directly, never through an environment proxy
	if *insecure && tr.TLSClientConfig != nil {
		tr.TLSClientConfig.InsecureSkipVerify = true
	}
	return &http.Client{Transport: tr}
}

// ------------------------------------------------------------------ aws-sdk-go-v2
func awsClient() *s3.Client {
	cfg, err := awsconfig.LoadDefaultConfig(context.Background(),
		awsconfig.WithRegion(*region),
		awsconfig.WithCredentialsProvider(credentials.NewStaticCredentialsProvider(*access, *secret, "")),
		awsconfig.WithHTTPClient(awshttp.NewBuildableClient().WithTransportOptions(func(tr *http.Transport) {
			tr.Proxy = nil // AWS_CA_BUNDLE may be set by the environment; BuildableClient accepts it
			if *insecure && tr.TLSClientConfig != nil {
				tr.TLSClientConfig.InsecureSkipVerify = true
			}
		})))
	if err != nil {
		emit(fail(err))
		os.Exit(2)
	}
	return s3.NewFromConfig(cfg, func(o *s3.Options) {
		o.BaseEndpoint = aws.String(*endpoint)
		o.UsePathStyle = *addr == "path"
		if *checksum == "required" {
			o.RequestChecksumCalculation = aws.RequestChecksumCalculationWhenRequired
			o.ResponseChecksumValidation = aws.ResponseChecksumValidationWhenRequired
		}
	})
}

func runAWS(ctx context.Context) result {
	c := awsClient()
	switch *op {
	case "list-buckets":
		o, err := c.ListBuckets(ctx, &s3.ListBucketsInput{})
		if err != nil {
			return fail(err)
		}
		names := []string{}
		for _, b := range o.Buckets {
			names = append(names, aws.ToString(b.Name))
		}
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"buckets": names}}
	case "create-bucket":
		_, err := c.CreateBucket(ctx, &s3.CreateBucketInput{Bucket: bucket})
		if err != nil {
			return fail(err)
		}
	case "head-bucket":
		_, err := c.HeadBucket(ctx, &s3.HeadBucketInput{Bucket: bucket})
		if err != nil {
			return fail(err)
		}
	case "put":
		data := readFile()
		_, err := c.PutObject(ctx, &s3.PutObjectInput{Bucket: bucket, Key: key, Body: bytes.NewReader(data)})
		if err != nil {
			return fail(err)
		}
	case "upload":
		data := readFile()
		up := manager.NewUploader(c, func(u *manager.Uploader) { u.PartSize = *partSize })
		_, err := up.Upload(ctx, &s3.PutObjectInput{Bucket: bucket, Key: key, Body: bytes.NewReader(data)})
		if err != nil {
			return fail(err)
		}
	case "get":
		in := &s3.GetObjectInput{Bucket: bucket, Key: key}
		if *rng != "" {
			in.Range = rng
		}
		o, err := c.GetObject(ctx, in)
		if err != nil {
			return fail(err)
		}
		b, err := io.ReadAll(o.Body)
		if err != nil {
			return fail(err)
		}
		writeOut(b)
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"len": len(b), "sha256": digest(b), "etag": aws.ToString(o.ETag)}}
	case "head":
		o, err := c.HeadObject(ctx, &s3.HeadObjectInput{Bucket: bucket, Key: key})
		if err != nil {
			return fail(err)
		}
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"len": aws.ToInt64(o.ContentLength), "etag": aws.ToString(o.ETag)}}
	case "list":
		ks := []string{}
		cps := []string{}
		if *v1 {
			o, err := c.ListObjects(ctx, &s3.ListObjectsInput{Bucket: bucket, Prefix: prefix, Delimiter: delimiter})
			if err != nil {
				return fail(err)
			}
			for _, x := range o.Contents {
				ks = append(ks, aws.ToString(x.Key))
			}
			for _, x := range o.CommonPrefixes {
				cps = append(cps, aws.ToString(x.Prefix))
			}
		} else {
			p := s3.NewListObjectsV2Paginator(c, &s3.ListObjectsV2Input{Bucket: bucket, Prefix: prefix, Delimiter: delimiter})
			for p.HasMorePages() {
				o, err := p.NextPage(ctx)
				if err != nil {
					return fail(err)
				}
				for _, x := range o.Contents {
					ks = append(ks, aws.ToString(x.Key))
				}
				for _, x := range o.CommonPrefixes {
					cps = append(cps, aws.ToString(x.Prefix))
				}
			}
		}
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"keys": ks, "prefixes": cps}}
	case "copy":
		src := *bucket + "/" + url.PathEscape(*srcKey)
		_, err := c.CopyObject(ctx, &s3.CopyObjectInput{Bucket: bucket, Key: key, CopySource: aws.String(src)})
		if err != nil {
			return fail(err)
		}
	case "delete":
		_, err := c.DeleteObject(ctx, &s3.DeleteObjectInput{Bucket: bucket, Key: key})
		if err != nil {
			return fail(err)
		}
	case "delete-many":
		objs := []s3types.ObjectIdentifier{}
		for _, k := range strings.Split(*keys, ",") {
			objs = append(objs, s3types.ObjectIdentifier{Key: aws.String(k)})
		}
		o, err := c.DeleteObjects(ctx, &s3.DeleteObjectsInput{Bucket: bucket, Delete: &s3types.Delete{Objects: objs}})
		if err != nil {
			return fail(err)
		}
		return result{OK: len(o.Errors) == 0, Status: 200, Extra: map[string]interface{}{"deleted": len(o.Deleted), "errors": len(o.Errors)}}
	case "delete-bucket":
		_, err := c.DeleteBucket(ctx, &s3.DeleteBucketInput{Bucket: bucket})
		if err != nil {
			return fail(err)
		}
	case "presign-get", "presign-put":
		ps := s3.NewPresignClient(c, s3.WithPresignExpires(time.Duration(*expires)*time.Second))
		var u string
		if *op == "presign-get" {
			r, err := ps.PresignGetObject(ctx, &s3.GetObjectInput{Bucket: bucket, Key: key})
			if err != nil {
				return fail(err)
			}
			u = r.URL
		} else {
			r, err := ps.PresignPutObject(ctx, &s3.PutObjectInput{Bucket: bucket, Key: key})
			if err != nil {
				return fail(err)
			}
			u = r.URL
		}
		return result{OK: true, Extra: map[string]interface{}{"url": u}}
	default:
		return result{OK: false, Code: "UnsupportedOp", Extra: map[string]interface{}{"op": *op}}
	}
	return result{OK: true, Status: 200}
}

// ------------------------------------------------------------------ minio-go
func minioClient() *minio.Client {
	u, err := url.Parse(*endpoint)
	if err != nil {
		emit(fail(err))
		os.Exit(2)
	}
	var cr *mcreds.Credentials
	if *sig == "v2" {
		cr = mcreds.NewStaticV2(*access, *secret, "")
	} else {
		cr = mcreds.NewStaticV4(*access, *secret, "")
	}
	lookup := minio.BucketLookupPath
	if *addr == "virtual" {
		lookup = minio.BucketLookupDNS
	}
	tr := httpClient().Transport
	c, err := minio.New(u.Host, &minio.Options{Creds: cr, Secure: u.Scheme == "https", Region: *region,
		BucketLookup: lookup, Transport: tr, TrailingHeaders: *trailing})
	if err != nil {
		emit(fail(err))
		os.Exit(2)
	}
	return c
}

func runMinio(ctx context.Context) result {
	c := minioClient()
	switch *op {
	case "list-buckets":
		bs, err := c.ListBuckets(ctx)
		if err != nil {
			return fail(err)
		}
		names := []string{}
		for _, b := range bs {
			names = append(names, b.Name)
		}
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"buckets": names}}
	case "create-bucket":
		if err := c.MakeBucket(ctx, *bucket, minio.MakeBucketOptions{Region: *region}); err != nil {
			return fail(err)
		}
	case "head-bucket":
		ok, err := c.BucketExists(ctx, *bucket)
		if err != nil {
			return fail(err)
		}
		if !ok {
			return result{OK: false, Status: 404, Code: "NoSuchBucket"}
		}
	case "put", "upload":
		data := readFile()
		opts := minio.PutObjectOptions{PartSize: uint64(*partSize)}
		if *op == "put" {
			opts.DisableMultipart = true
		}
		if *trailing {
			// AutoChecksum covers multipart parts only; a single PUT streams a checksum trailer
			// (STREAMING-AWS4-HMAC-SHA256-PAYLOAD-TRAILER over HTTP) only with an explicit Checksum.
			opts.AutoChecksum = minio.ChecksumCRC32C
			opts.Checksum = minio.ChecksumCRC32C
		}
		_, err := c.PutObject(ctx, *bucket, *key, bytes.NewReader(data), int64(len(data)), opts)
		if err != nil {
			return fail(err)
		}
	case "get":
		opts := minio.GetObjectOptions{}
		if *rng != "" {
			var a, b int64
			if _, err := fmt.Sscanf(*rng, "bytes=%d-%d", &a, &b); err == nil {
				_ = opts.SetRange(a, b)
			}
		}
		o, err := c.GetObject(ctx, *bucket, *key, opts)
		if err != nil {
			return fail(err)
		}
		b, err := io.ReadAll(o)
		if err != nil {
			return fail(err)
		}
		writeOut(b)
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"len": len(b), "sha256": digest(b)}}
	case "head":
		st, err := c.StatObject(ctx, *bucket, *key, minio.StatObjectOptions{})
		if err != nil {
			return fail(err)
		}
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"len": st.Size, "etag": st.ETag}}
	case "list":
		ks, cps := []string{}, []string{}
		for o := range c.ListObjects(ctx, *bucket, minio.ListObjectsOptions{Prefix: *prefix, Recursive: *delimiter == "", UseV1: *v1}) {
			if o.Err != nil {
				return fail(o.Err)
			}
			if strings.HasSuffix(o.Key, "/") && o.Size == 0 && o.ETag == "" {
				cps = append(cps, o.Key)
			} else {
				ks = append(ks, o.Key)
			}
		}
		return result{OK: true, Status: 200, Extra: map[string]interface{}{"keys": ks, "prefixes": cps}}
	case "copy":
		_, err := c.CopyObject(ctx, minio.CopyDestOptions{Bucket: *bucket, Object: *key},
			minio.CopySrcOptions{Bucket: *bucket, Object: *srcKey})
		if err != nil {
			return fail(err)
		}
	case "delete":
		if err := c.RemoveObject(ctx, *bucket, *key, minio.RemoveObjectOptions{}); err != nil {
			return fail(err)
		}
	case "delete-many":
		ch := make(chan minio.ObjectInfo)
		go func() {
			for _, k := range strings.Split(*keys, ",") {
				ch <- minio.ObjectInfo{Key: k}
			}
			close(ch)
		}()
		nerr := 0
		var last error
		for e := range c.RemoveObjects(ctx, *bucket, ch, minio.RemoveObjectsOptions{}) {
			nerr++
			last = e.Err
		}
		if nerr > 0 {
			r := fail(last)
			r.Extra["errors"] = nerr
			return r
		}
	case "delete-bucket":
		if err := c.RemoveBucket(ctx, *bucket); err != nil {
			return fail(err)
		}
	case "presign-get":
		u, err := c.PresignedGetObject(ctx, *bucket, *key, time.Duration(*expires)*time.Second, nil)
		if err != nil {
			return fail(err)
		}
		return result{OK: true, Extra: map[string]interface{}{"url": u.String()}}
	case "presign-put":
		u, err := c.PresignedPutObject(ctx, *bucket, *key, time.Duration(*expires)*time.Second)
		if err != nil {
			return fail(err)
		}
		return result{OK: true, Extra: map[string]interface{}{"url": u.String()}}
	default:
		return result{OK: false, Code: "UnsupportedOp", Extra: map[string]interface{}{"op": *op}}
	}
	return result{OK: true, Status: 200}
}

func main() {
	flag.Parse()
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()
	var r result
	if *sdk == "minio" {
		r = runMinio(ctx)
	} else {
		r = runAWS(ctx)
	}
	emit(r)
	if !r.OK {
		os.Exit(1)
	}
}
