# null → haproxy

cells: 456 compared, 6 regressions, 0 fixed, 0 other changes, 0 backend (direct) changes, 0 only in null, 0 only in haproxy

## Regressions (6)

- **get-key-unicode-raw-utf8** [path] on silo: ok → **W**
  - null: direct=200 via=200
  - haproxy: direct=200 via=400 400 len=90
    - status: direct=200 via=400
    - request not seen by the backend-side tap
- **get-key-unicode-raw-utf8** [vhost] on silo: ok → **W**
  - null: direct=200 via=200
  - haproxy: direct=200 via=400 400 len=90
    - status: direct=200 via=400
    - request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [path] on silo: ok → **W**
  - null: direct=200 via=200
  - haproxy: direct=200 via=400 400
    - status: direct=200 via=400
    - state: keys direct-only=['ü-nicode'] via-only=[]
    - state: versions direct=[['ü-nicode', 'Version', 'true']] via=[]
    - request not seen by the backend-side tap
- **put-key-unicode-raw-utf8** [vhost] on silo: ok → **W**
  - null: direct=200 via=200
  - haproxy: direct=200 via=400 400
    - status: direct=200 via=400
    - state: keys direct-only=['ü-nicode'] via-only=[]
    - state: versions direct=[['ü-nicode', 'Version', 'true']] via=[]
    - request not seen by the backend-side tap
- **put-meta-120-headers** [path] on silo: ok → **W**
  - null: direct=200 via=200
  - haproxy: direct=200 via=400 400
    - status: direct=200 via=400
    - state: keys direct-only=['k'] via-only=[]
    - state: versions direct=[['k', 'Version', 'true']] via=[]
    - request not seen by the backend-side tap
- **put-meta-120-headers** [vhost] on silo: ok → **W**
  - null: direct=200 via=200
  - haproxy: direct=200 via=400 400
    - status: direct=200 via=400
    - state: keys direct-only=['k'] via-only=[]
    - state: versions direct=[['k', 'Version', 'true']] via=[]
    - request not seen by the backend-side tap

## Fixed (0)


## Other cell changes (0)


## Backend behaviour changed (direct path) (0)
