#!perl
use strict;
use warnings;
use Test::More;
use FindBin;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $url = $ENV{FROBNITZ_TEST_URL}
    || 'https://www.youtube.com/watch?v=dQw4w9WgXcQ';

my $f = Acme::Frobnitz->new;

my $file = eval { $f->download($url) };
is($@, '', 'download() did not throw') or diag("download error: $@");
ok(defined $file, 'download() returned a filename') or diag('no filename');
SKIP: {
    skip 'no downloaded file', 3 unless defined $file && -f $file;
    ok(-s $file > 0, "downloaded file is non-empty: $file");

    my $watermarked = eval { $f->add_watermark($file) };
    is($@, '', 'add_watermark() did not throw') or diag("watermark error: $@");
    ok(defined $watermarked && -f $watermarked && -s $watermarked > 0,
        "watermarked file exists and is non-empty: " . ($watermarked // 'undef'));
}

done_testing();
