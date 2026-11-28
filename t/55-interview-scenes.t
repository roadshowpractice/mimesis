#!perl
# Structural test for the alternating-speaker scene splitter.
#
# It does NOT assert which cluster is the host or that the labels are correct;
# it asserts the scene contract: >=2 scenes, strictly alternating, contiguous,
# non-overlapping, all positive length.
use strict;
use warnings;
use Test::More;
use File::Temp qw(tempdir);
use JSON::PP;
use IPC::System::Simple qw(capturex);
use FindBin;
use File::Spec;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $wav = $ENV{IMAGINATION_TEST_OPENING}
    || '/home/perl/Desktop/agents/2026-11-27/perl/imagination_openings/ORbjnwP3tBc/opening.wav';
my $srt = $ENV{IMAGINATION_TEST_OPENING_SRT}
    || '/home/perl/Desktop/agents/2026-11-27/perl/imagination_openings/ORbjnwP3tBc/opening.srt';
plan skip_all => "opening audio not found: $wav" unless -f $wav;

my $f = Acme::Frobnitz->new;
my $py = $f->python_path;
my $script = File::Spec->catfile($f->repo_root, 'bin', 'interview_scene_split.py');
my $tmp = tempdir(CLEANUP => 1);
my $out = "$tmp/scenes";

my @args = ($py, $script, $wav, '--out', $out);
push @args, ('--srt', $srt) if -f $srt;
my $json = capturex(@args);
my $summary = decode_json($json);

ok($summary->{scene_count} >= 2, "at least two scenes (got $summary->{scene_count})");
ok($summary->{alternates}, 'speakers strictly alternate');

open(my $fh, '<', "$out/scenes.json") or die "scenes.json: $!";
local $/;
my $doc = decode_json(<$fh>);
close $fh;
my @s = @{ $doc->{scenes} };
is(scalar @s, $summary->{scene_count}, 'scene count matches summary');

my $prev_end = $s[0]{end};
my $ok_contig = 1;
my $ok_pos = 1;
for my $i (0 .. $#s) {
    my $len = $s[$i]{end} - $s[$i]{start};
    $ok_pos = 0 if $len <= 0;
    $ok_contig = 0 if $i > 0 && abs($s[$i]{start} - $prev_end) > 0.01;
    $prev_end = $s[$i]{end};
}
ok($ok_pos, 'every scene has positive duration');
ok($ok_contig, 'scenes are contiguous and non-overlapping');
is($s[0]{start}, 0, 'first scene starts at 0');
cmp_ok(abs($s[-1]{end} - $doc->{duration_s}), '<=', 0.01, 'last scene ends at duration');

done_testing();
