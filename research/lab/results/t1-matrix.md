# T1 dispatch / fall-through matrix

Each cell: side effect (bold) or HTTP status + S3 error code. Bucket cases use an empty bucket.

| Case | Request | ceph-rgw | garage | rustfs | versitygw | cloudserver | s3proxy | minio | silo | seaweedfs |
|---|---|---|---|---|---|---|---|---|---|---|
| F01 | `DELETE /b?publicAccessBlock (empty bucket)` | 204 | 501 NotImplemented | 204 | 501 NotImplemented | 501 NotImplemented | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 204 |
| F02 | `DELETE /b?ownershipControls` | **BUCKET DELETED** | 501 NotImplemented | 501 NotImplemented | 204 | **BUCKET DELETED** | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 404 OwnershipControlsNotFoundError |
| F03 | `DELETE /b?analytics&id=x` | **BUCKET DELETED** | 501 NotImplemented | 501 NotImplemented | 501 NotImplemented | 501 NotImplemented | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented |
| F04 | `DELETE /b?intelligent-tiering&id=x` | **BUCKET DELETED** | 501 NotImplemented | 501 NotImplemented | 501 NotImplemented | **BUCKET DELETED** | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented |
| F05 | `DELETE /b?metadataTable` | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented |
| F06 | `DELETE /b?zzunknown` | **BUCKET DELETED** | **BUCKET DELETED** | **BUCKET DELETED** | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented |
| F07 | `DELETE /b?lifecycle` | 204 | 204 | 204 | 501 NotImplemented | 204 | 501 NotImplemented | 204 | 204 | 204 |
| F08 | `DELETE /b?ACL (case variant)` | **BUCKET DELETED** | **BUCKET DELETED** | **BUCKET DELETED** | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented | **BUCKET DELETED** | **BUCKET DELETED** | 501 NotImplemented |
| F09 | `PUT /newbucket?zzunknown` | **BUCKET CREATED** | **BUCKET CREATED** | **BUCKET CREATED** | **BUCKET CREATED** | **BUCKET CREATED** | **BUCKET CREATED** | **BUCKET CREATED** | **BUCKET CREATED** | 501 NotImplemented |
| F10 | `PUT /newbucket?publicAccessBlock + body` | 404 NoSuchBucket | 404 NoSuchBucket | 404 NoSuchBucket | 404 NoSuchBucket | 501 NotImplemented | 501 NotImplemented | 400 MalformedXML | 400 MalformedXML | 404 NoSuchBucket |
| F11 | `PUT /newbucket?abac + body` | 400 InvalidArgument | 400 InvalidRequest | 501 NotImplemented | **BUCKET CREATED** | 400 MalformedXML | **BUCKET CREATED** | 400 MalformedXML | 400 MalformedXML | 501 NotImplemented |
| F12 | `PUT /newbucket?Tagging (case variant) + body` | 400 InvalidArgument | 400 InvalidRequest | 400 MalformedXML | **BUCKET CREATED** | 400 MalformedXML | **BUCKET CREATED** | 400 MalformedXML | 400 MalformedXML | 501 NotImplemented |
| F13 | `GET /b?zzunknown` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `Error` |
| F14 | `GET /b?acl&policy (two markers)` | `AccessControlPolicy` | `Error` | `AccessControlPolicy` | `Error` | `AccessControlPolicy` | `AccessControlPolicy` | `Error` | `Error` | `Error` |
| F15 | `GET /b?policy&acl (order swapped)` | `AccessControlPolicy` | `Error` | `AccessControlPolicy` | `Error` | `AccessControlPolicy` | `AccessControlPolicy` | `Error` | `Error` | `Error` |
| F16 | `GET /b?ACL (case variant)` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `ListBucketResult` | `Error` |
| F17 | `GET /b?%61cl (percent-encoded name)` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` |
| F18 | `GET /b?acl=x (marker with value)` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` | `AccessControlPolicy` |
| F19 | `GET /b?versioning&tagging` | `VersioningConfiguration` | `Error` | `Error` | `Error` | `VersioningConfiguration` | `Error` | `VersioningConfiguration` | `VersioningConfiguration` | `Error` |
| F20 | `PUT /b/k?retention + retention XML` | 400 InvalidRequest | 501 NotImplemented | 400 InvalidRequest | 400 InvalidRequest | 400 InvalidRequest | 501 NotImplemented | 400 MissingContentMD5 | 400 MissingContentMD5 | 400 InvalidRequest |
| F21 | `PUT /b/k?legal-hold + legal-hold XML` | 400 InvalidRequest | 501 NotImplemented | 400 InvalidRequest | 400 InvalidRequest | 400 InvalidRequest | 501 NotImplemented | 400 MissingContentMD5 | 400 MissingContentMD5 | 400 InvalidRequest |
| F22 | `PUT /b/k?annotation&annotationName=a + body` | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | 501 NotImplemented | 501 NotImplemented | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** |
| F23 | `PUT /b/k?encryption + body` | **OBJ OVERWRITTEN** | 400 InvalidRequest | 400 MalformedXML | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** |
| F24 | `PUT /b/k?zzunknown + body` | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** |
| F25 | `PUT /b/k?x-id=PutObjectAcl + body` | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | 400 MalformedXML | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** |
| F26 | `PUT /b/k?uploadId=x (no partNumber)` | 400 InvalidArgument | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | 405 MethodNotAllowed | **OBJ OVERWRITTEN** | 400 InvalidArgument | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | 400 InvalidArgument |
| F27 | `PUT /b/k?partNumber=1 (no uploadId)` | **OBJ OVERWRITTEN** | 400 InvalidRequest | **OBJ OVERWRITTEN** | 400 InvalidArgument | 404 NoSuchUpload | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | 400 InvalidArgument |
| F28 | `PUT /b/k?Tagging (case) + tagging XML` | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** |
| F29 | `PUT /b/k?%74agging (encoded) + tagging XML` | 200 | 501 NotImplemented | 200 | 200 | 200 | 501 NotImplemented | 200 | 200 | 200 |
| F30 | `PUT /b/k?tagging&acl + tagging XML` | 400 InvalidArgument | 400 InvalidRequest | 400 MalformedXML | 200 | 400 MalformedACLError | 501 NotImplemented | 500 InternalError | 500 InternalError | 400 InvalidRequest |
| F31 | `DELETE /b/k?annotation&annotationName=a` | **OBJ DELETED** | **OBJ DELETED** | 501 NotImplemented | 501 NotImplemented | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** |
| F32 | `DELETE /b/k?encryption` | **OBJ DELETED** | 400 InvalidRequest | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** |
| F33 | `DELETE /b/k?zzunknown` | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** |
| F34 | `DELETE /b/k?Tagging (case variant)` | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** |
| F35 | `DELETE /b/k?x-id=DeleteObjectTagging` | **OBJ DELETED** | **OBJ DELETED** | 204 | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** | **OBJ DELETED** |
| F36 | `PUT /b/k?x-id=GetObject + body` | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | 400 InvalidRequest | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** | **OBJ OVERWRITTEN** |
| F37 | `DELETE /b/k?uploadId=x` | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload | 404 NoSuchUpload |
| F38 | `DELETE /b/k?tagging&uploadId=x` | 404 NoSuchKey | 501 NotImplemented | 204 | 204 | 404 NoSuchUpload | 501 NotImplemented | 404 NoSuchUpload | 404 NoSuchUpload | 400 InvalidRequest |
