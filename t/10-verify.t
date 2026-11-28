#!perl
use strict;
use warnings;
use Test::More;
use File::Spec;
use FindBin;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $f = Acme::Frobnitz->new;

ok($f->verify_file(__FILE__), 'verify_file accepts this test file');

my $missing = File::Spec->catfile(File::Spec->tmpdir, "acme-frobnitz-missing-$$");
ok(!-e $missing, 'missing path really is missing');
ok(!$f->verify_file($missing), 'verify_file rejects a missing file');

done_testing();
