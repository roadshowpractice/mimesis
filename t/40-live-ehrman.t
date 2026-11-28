#!perl
# One Bart Ehrman video per run: download + watermark.
#
# Why this file exists next to t/20-live-pipeline.t: that test already exercises
# the same Acme::Frobnitz->download / ->add_watermark path for whatever URL is in
# FROBNITZ_TEST_URL. This one pins the Bart Ehrman video list
# (t/data/bart_ehrman_urls.txt: Misquoting Jesus set + related uploads) and runs
# exactly ONE entry per invocation, so a
# failure is attributable to a single video. t/run-ehrman.sh loops the list.
#
#   prove -l t/40-live-ehrman.t                 # first URL
#   BART_INDEX=2 prove -l t/40-live-ehrman.t    # third URL
#   BART_URL=https://... prove -l t/40-live-ehrman.t
#
# Live: downloads real media (data/harness/<date>/, gitignored).
use strict;
use warnings;
use Test::More;
use File::Spec;
use FindBin;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $list = File::Spec->catfile($FindBin::Bin, 'data', 'bart_ehrman_urls.txt');
my @urls;
if (-f $list) {
    open(my $fh, '<', $list) or BAIL_OUT("cannot read $list: $!");
    while (my $line = <$fh>) {
        $line =~ s/#.*//;
        $line =~ s/^\s+|\s+$//g;
        push @urls, $line if length $line;
    }
    close $fh;
}

my $url = $ENV{BART_URL};
unless ($url) {
    plan skip_all => "no URLs in $list" unless @urls;
    my $index = defined $ENV{BART_INDEX} && $ENV{BART_INDEX} =~ /^\d+$/
        ? $ENV{BART_INDEX} : 0;
    plan skip_all => "BART_INDEX $index out of range (1.." . scalar(@urls) . " urls)"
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
