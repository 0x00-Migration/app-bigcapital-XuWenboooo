-----BEGIN PGP SIGNED MESSAGE-----
Hash: SHA512

Format: 3.0 (quilt)
Source: redis
Binary: redis, redis-sentinel, redis-server, redis-tools
Architecture: any all
Version: 5:7.0.15-1ubuntu0.24.04.5
Maintainer: Ubuntu Developers <ubuntu-devel-discuss@lists.ubuntu.com>
Homepage: https://redis.io/
Standards-Version: 4.6.2
Vcs-Browser: https://salsa.debian.org/lamby/pkg-redis
Vcs-Git: https://salsa.debian.org/lamby/pkg-redis.git -b debian/experimental
Testsuite: autopkgtest
Build-Depends: debhelper-compat (= 13), dpkg-dev (>= 1.17.14), libhiredis-dev (>= 0.14.0), libjemalloc-dev [linux-any], liblua5.1-dev, liblzf-dev, libssl-dev, libsystemd-dev, lua-bitop-dev, lua-cjson-dev, openssl <!nocheck>, pkg-config, procps <!nocheck>, tcl <!nocheck>, tcl-tls <!nocheck>
Package-List:
 redis deb database optional arch=all
 redis-sentinel deb database optional arch=any
 redis-server deb database optional arch=any
 redis-tools deb database optional arch=any
Checksums-Sha1:
 b5d51660215a5402d146b8ec045ae712a14783de 3025940 redis_7.0.15.orig.tar.gz
 dbf5702c6b7c634544db6399439ed0b71c0d00f6 35984 redis_7.0.15-1ubuntu0.24.04.5.debian.tar.xz
Checksums-Sha256:
 4b1dc4ee6d622a09fff9c6777191209750fb5e5a725ef78ea012d6eef4c22982 3025940 redis_7.0.15.orig.tar.gz
 0907a11eb30008be3f96b3602060298bd2120e573001e3839be270017a6be4fe 35984 redis_7.0.15-1ubuntu0.24.04.5.debian.tar.xz
Files:
 d4572b9ddf01b3aeeb43859119ad62f9 3025940 redis_7.0.15.orig.tar.gz
 26f3ca1df1c58cfe1406c00359c45b99 35984 redis_7.0.15-1ubuntu0.24.04.5.debian.tar.xz
Original-Maintainer: Chris Lamb <lamby@debian.org>

-----BEGIN PGP SIGNATURE-----

iQJJBAEBCgAzFiEEtRfrew6pdwIoMwoVCAtKrXuB4gkFAmq/bN0VHGh1cm1hbkBj
YW5vbmljYWwuY29tAAoJEAgLSq17geIJTEsQAIai2OKpdaxM1PaS3CJF1hccQv72
Wxx/WEc3W+CtTlPcEVhRjLRk8ehS7fu6Tp+IJg2UTvC837SvGz5CUmTvue6ncDnE
xHEWRMp2MQptVZSfLAwrJUj19tel4Mh+muYIgbfgVW5CR86+9/toydeyaRBb/NXP
L87bclPUbFWRp0r3dRncR7vJIm4HuI02gdeVJVbmPbc4DYGBT7wguM0UWJur89uD
OhcMrzzrcvZq/qvGKsnGttAUcAjZl5CWV3v/abBF9JlEEC5Pl8n3IQbM6YmRUMwc
wDS7VNEtyxi0QiENLJqQ4MSf6F0Yq5WUXq4iFdT8j0Kd/hVitH6k9WacHJji6ki4
2QMZnd1CRgldoNlyN5UlEYCw8euEKfwq21R4fDVvGR1cGmtDd9hv2azmZsDPyIhP
AEpz5Fj/Unkx0OW5ritIxbDWEvy6HmNJu9FWFVGsVBJzlD4X0xvnsXaUVdvisgjN
D7IEMRgb+b99DgGi29VlO+FxGXUBPpaGCEDJY1bQQR181u24gjj6cEkw+6fQm3mB
5Cj8Av0PrM6MEhwoyLDBWLGyBMSAL/Bi18N9RMeHN5G449fXZKvO7WnjcTPrPJlr
DQOgXH3oroiOj97s5wMPv0RYvTjuma8j2ywhI1mUm+ch49XEUQzJNmtsOSgc9Il7
XdvSmiPzMDFVbzBB
=9yyc
-----END PGP SIGNATURE-----
