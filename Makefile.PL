use 5.006;
use strict;
use warnings;
use ExtUtils::MakeMaker;

WriteMakefile(
    NAME             => 'Acme::Frobnitz',
    AUTHOR           => q{Perl Gonzales <perlgonzales72@gmail.com>},
    VERSION_FROM     => 'lib/Acme/Frobnitz.pm',
    ABSTRACT_FROM    => 'lib/Acme/Frobnitz.pm',
    LICENSE          => 'artistic_2',
    MIN_PERL_VERSION => '5.006',
    CONFIGURE_REQUIRES => {
        'ExtUtils::MakeMaker' => '6.64',
    },
    TEST_REQUIRES => {
        'Test::More' => '0.88',
    },
    PREREQ_PM => {
        'IPC::System::Simple' => 0,
    },
);
