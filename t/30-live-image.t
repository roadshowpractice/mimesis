#!perl
use strict;
use warnings;
use Test::More;
use FindBin;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $article = $ENV{FROBNITZ_TEST_ARTICLE}
    || 'https://jetss.com/2026/11/06/flavio-bolsonaro-meets-jim-caviezel-at-conservative-gala-at-trumps-mar-a-lago/';

my $f = Acme::Frobnitz->new;

my $info = eval { $f->fetch_primary_image($article) };
is($@, '', 'fetch_primary_image() did not throw')
    or diag("image fetch error: $@");

SKIP: {
    skip 'no image info', 8 unless $info;

    is($info->{content_type}, 'image/webp', 'declared content type is image/webp');
    is($info->{format}, 'WEBP', 'bytes decode as WEBP');
    is($info->{width}, 1200, 'image width is 1200');
    is($info->{height}, 801, 'image height is 801');
    like($info->{sha256}, qr/^[0-9a-f]{64}$/, 'sha256 is a 64-char hex digest');
    like(
        $info->{image_url},
        qr{/wp-content/uploads/2026/11/feature-.*\.webp$},
        'og:image points at the article feature image',
    );
    ok(defined $info->{bytes} && $info->{bytes} > 0, 'image byte count is positive');
    ok(-f $info->{path} && -s $info->{path} > 0, 'image saved and non-empty');
}

done_testing();
