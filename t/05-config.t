#!perl
use strict;
use warnings;
use Test::More;
use File::Spec;
use FindBin;

use lib "$FindBin::Bin/../lib";
use Acme::Frobnitz;

my $f = Acme::Frobnitz->new;

my $root = $f->repo_root;
ok($root && -d $root, "repo root resolves: $root");
ok(-f File::Spec->catfile($root, 'conf', 'app_config.json'),
    'conf/app_config.json exists');

for my $script (qw(call_download.py call_watermark.py)) {
    my $path = eval { $f->script_path($script) };
    is($@, '', "script_path($script) does not die");
    ok($path && -f $path, "bin/$script exists");
}

my $python = $f->python_path;
ok($python, "python interpreter selected: $python");
ok($python eq 'python3' || -x $python, 'interpreter is executable');

done_testing();
