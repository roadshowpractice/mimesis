#!perl
# Voice-range probe for the Imagination Podcast opening.
#
# Tests two things with sound only:
#   1. a held-out HOST segment (the short preamble) sits inside the host's core
#      F0 range, established from her long introduction;
#   2. the OPENING PRAYER is outside that core range — a candidate different
#      speaker (or a deliberately different delivery register).
#
# This is a range probe, not speaker identification. F0 median is coarse; a pass
# means "inside/outside the host's narrow core", not "same person/different person".
#
# Uses the already-downloaded ORbjnwP3tBc episode. Skips if the media is absent.
use strict;
use warnings;
use Test::More;
use File::Spec;
use FindBin;
use JSON::PP;
use IPC::System::Simple qw(capturex);

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $video = $ENV{IMAGINATION_TEST_VIDEO}
    || '/home/perl/repos/dl_wm/outputs/2026-11-27/youtube__ORbjnwP3tBc/youtube__ORbjnwP3tBc.mp4';
plan skip_all => "media not found: $video" unless -f $video;

my $f  = Acme::Frobnitz->new;
my $py = $f->python_path;
my $helper = File::Spec->catfile($f->repo_root, 'bin', 'voice_range.py');

my $json = capturex(
    $py, $helper,
    '--audio', $video,
    '--range', 'host_intro=94.2:375.6',
    '--range', 'host_preamble=56.6:94.2',
    '--range', 'prayer=0:54.4',
    '--range', 'guest=375.6:600',
);
my $d = decode_json($json);
my $r = $d->{ranges};

my $host = $r->{host_intro}{f0}{median_hz};
my $pre  = $r->{host_preamble}{f0}{median_hz};
my $pray = $r->{prayer}{f0}{median_hz};
my $guest = $r->{guest}{f0}{median_hz};
diag(sprintf("F0 medians: host=%s Hz preamble=%s Hz prayer=%s Hz guest=%s Hz",
             $host, $pre, $pray, $guest));

# 1. A held-out host segment should be inside the host's core range.
cmp_ok(abs($pre - $host), '<=', 10,
       "host preamble F0 is within the host's core range (+/-10 Hz)");
cmp_ok(abs($r->{host_preamble}{centroid_hz} - $r->{host_intro}{centroid_hz}), '<=', 300,
       "host preamble centroid is within the host's range (+/-300 Hz)");

# 2. The opening prayer may be a different speaker/register: outside the core.
cmp_ok(abs($pray - $host), '>', 10,
       "opening prayer F0 is outside the host's core range (candidate different speaker)");

# Diagnostic only: the guest is included so the range is visible, not asserted.
diag(sprintf("guest vs host: %.1f Hz (not asserted; guest may or may not separate)",
             abs($guest - $host)));

done_testing();
