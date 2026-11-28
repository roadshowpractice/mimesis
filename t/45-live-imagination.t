#!perl
# The Imagination Podcast — live harness test for the 17 watched videos.
#
# This is a separate test from t/40-live-ehrman.t: it carries its own URL list
# (all 17 captured videos) and runs exactly ONE per invocation, so a failure is
# attributable to a single video.
#
#   prove -l t/45-live-imagination.t               # first URL
#   IMAGINATION_INDEX=4 prove -l t/45-live-imagination.t
#   IMAGINATION_URL=https://... prove -l t/45-live-imagination.t
#
# Live: downloads real media (data/harness/<date>/, gitignored).
use strict;
use warnings;
use Test::More;
use FindBin;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my @urls = qw(
https://www.youtube.com/watch?v=YWgjdALf1g4
https://www.youtube.com/watch?v=TzqdObZmH8E
https://www.youtube.com/watch?v=vea5c2hySI0
https://www.youtube.com/watch?v=4G-BBdqZHFE
https://www.youtube.com/watch?v=rKNf27vRsOU
https://www.youtube.com/watch?v=KRRel9LgK0o
https://www.youtube.com/watch?v=yH-xPEzFXe0
https://www.youtube.com/watch?v=jYaxNhME_7s
https://www.youtube.com/watch?v=JgTKNQ1921Y
https://www.youtube.com/watch?v=N0hSurjevzQ
https://www.youtube.com/watch?v=HUHJAZ17Rf0
https://www.youtube.com/watch?v=4wUYqDRJjC0
https://www.youtube.com/watch?v=ORbjnwP3tBc
https://www.youtube.com/watch?v=dDNS3T7cNOM
https://www.youtube.com/watch?v=s_Tim0v2CXU
https://www.youtube.com/watch?v=28zJLP1wGEM
https://www.youtube.com/watch?v=brfhYsUhYlk
);

my $url = $ENV{IMAGINATION_URL};
unless ($url) {
    plan skip_all => "no URLs in the Imagination list" unless @urls;
    my $index = defined $ENV{IMAGINATION_INDEX} && $ENV{IMAGINATION_INDEX} =~ /^\d+$/
        ? $ENV{IMAGINATION_INDEX} : 0;
    plan skip_all => "IMAGINATION_INDEX $index out of range (0.." . $#urls . ")"
        if $index > $#urls;
    $url = $urls[$index];
}

my $id = $url;
$id = $1 if $url =~ /[?&]v=([\w-]+)/;
diag("video: $url");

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
