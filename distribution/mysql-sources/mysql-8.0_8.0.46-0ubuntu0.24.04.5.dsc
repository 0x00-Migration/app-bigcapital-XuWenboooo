-----BEGIN PGP SIGNED MESSAGE-----
Hash: SHA512

Format: 3.0 (quilt)
Source: mysql-8.0
Binary: libmysqlclient21, libmysqlclient-dev, mysql-client-core-8.0, mysql-client-8.0, mysql-server-core-8.0, mysql-server-8.0, mysql-server, mysql-client, mysql-testsuite, mysql-testsuite-8.0, mysql-source-8.0, mysql-router
Architecture: any all
Version: 8.0.46-0ubuntu0.24.04.5
Maintainer: Ubuntu Developers <ubuntu-devel-discuss@lists.ubuntu.com>
Uploaders: Norbert Tretkowski <norbert@tretkowski.de>, Clint Byrum <clint@ubuntu.com>, James Page <jamespage@debian.org>, Robie Basak <robie@justgohome.co.uk>, Lars Tangvald <lars.tangvald@oracle.com>, Lena Voytek <lena@voytek.dev>
Homepage: http://dev.mysql.com/
Standards-Version: 3.9.8
Vcs-Browser: https://salsa.debian.org/mariadb-team/mysql
Vcs-Git: https://salsa.debian.org/mariadb-team/mysql.git -b mysql-8.0/debian/latest
Testsuite: autopkgtest
Testsuite-Triggers: libexpect-perl
Build-Depends: bison, chrpath, cmake, debhelper (>= 9.20160709), dh-apparmor, dpkg-dev (>= 1.16.1~), libaio-dev [linux-any], libcurl4-openssl-dev, libedit-dev, libevent-dev, libexpect-perl, libicu-dev, libjson-perl, liblz4-dev (>= 0.0~r131), libmecab-dev, libncurses5-dev (>= 5.0-6), libnuma-dev [amd64 arm64 i386 mips mips64el mipsel powerpc ppc64el], libprotobuf-dev, libprotoc-dev, libssl-dev, libtirpc-dev, libwrap0-dev (>= 7.6-8.3), libzstd-dev, lsb-release, lz4, perl, pkg-config, po-debconf, protobuf-compiler, psmisc, unzip, zlib1g-dev (>= 1:1.1.3-5)
Package-List:
 libmysqlclient-dev deb libdevel optional arch=any
 libmysqlclient21 deb libs optional arch=any
 mysql-client deb database optional arch=all
 mysql-client-8.0 deb database optional arch=any
 mysql-client-core-8.0 deb database optional arch=any
 mysql-router deb database optional arch=any
 mysql-server deb database optional arch=all
 mysql-server-8.0 deb database optional arch=any
 mysql-server-core-8.0 deb database optional arch=any
 mysql-source-8.0 deb database optional arch=any
 mysql-testsuite deb database optional arch=all
 mysql-testsuite-8.0 deb database optional arch=any
Checksums-Sha1:
 5371ffebb8921f00392f98b0b301550e9853b61e 492495969 mysql-8.0_8.0.46.orig.tar.gz
 204a43eedfec66f4c7459ffc3933a3bef7eb264a 344268 mysql-8.0_8.0.46-0ubuntu0.24.04.5.debian.tar.xz
Checksums-Sha256:
 dff4332ee7f8f37fc0516c66763600a22a81c8192c743c477b6484206e314f2f 492495969 mysql-8.0_8.0.46.orig.tar.gz
 02e2c2f87b1a10922066abd4a37a93c87e9843dc811a045ec1ef0075a9cc2a82 344268 mysql-8.0_8.0.46-0ubuntu0.24.04.5.debian.tar.xz
Files:
 74cf76377b30f68815b3a711cd6bf715 492495969 mysql-8.0_8.0.46.orig.tar.gz
 c9037f4cc31c9a4bdb21975b589a3b8d 344268 mysql-8.0_8.0.46-0ubuntu0.24.04.5.debian.tar.xz
Original-Maintainer: Debian MySQL Maintainers <pkg-mysql-maint@lists.alioth.debian.org>

-----BEGIN PGP SIGNATURE-----

iQIzBAEBCgAdFiEEUMSg3c8x5FLOsZtRZWnYVadEvpMFAmrgtSQACgkQZWnYVadE
vpOd8hAAkR4zUEsX7fG5JhH4LH4WpxAYW9jqFgqpokFZhldacC1S3T+e4sxc2HiG
1o30hojx5Ysfzu+tz1/pp7N6NUoZFlWGe6pAT+cp8gJ0eZbqHTc8LO0+V91F8lGf
vyTGBaHSBCpAuBKCYAZFfQFbnVX7maBeLwCpD0kLVl46YjJykuz+W+AtgiV01WYk
Ia5M0VqWrZJiwzUwmeYv2MaEGjUstYKeJ3AVjY9d54GCXHy8B+gCoLJ6LQejmfTj
8G4b3Tx+MBtmczBV4o2WfxG9QHKl6AvMMtyaVFYoUuwSIZt+UzqrLspzfuXyirCk
H1Z9jng3NodpHrUqDLhnC0ks9nJ3hHlL+Zgx9h8enxqUmOXio3yoFwC/NCShFIbR
dsl+RfcyeeUF+Xn3Z5K0M53sBp6OvAvsI8j5zkyCiBB1gxHn88lSMwCE8pRENzGT
z2bZzPhxOnaEaxKVagfzPiwdYh+Nk49CmtpoRNEHRm/CUe+ml29z9tzeotc3FMb1
A6py00gIWxU4UgDEFNkaM6Gy5yD/P11ODJ3l+BBTSuXXeJHADJwjn7YREA8H8usc
WnY3Ng7qLZtPvEyHNp8fRF/KZtcifshgJbQxvV9zwDlVShldlygoNRxh3vY2hpyH
opJjqmEejSRBRN7ZzGsHI44rXIYuiiHEgJOjYMjrzAEcl6GJMJI=
=gA10
-----END PGP SIGNATURE-----
