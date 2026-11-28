package Acme::Frobnitz;

use strict;
use warnings;

use Cwd qw(abs_path getcwd);
use File::Basename qw(dirname);
use File::Spec;
use File::stat;
use POSIX qw(strftime);
use IPC::System::Simple qw(capturex);

our $VERSION = '0.06';

sub new {
    my ($class, %args) = @_;
    return bless { %args }, $class;
}

sub repo_root {
    my ($self) = @_;
    return $self->{repo_root} if $self->{repo_root};
    my $here = abs_path(__FILE__);
    my $root = abs_path(
        File::Spec->catdir(dirname($here), File::Spec->updir, File::Spec->updir)
    );
    return $self->{repo_root} = $root;
}

sub script_path {
    my ($self, $name) = @_;
    my $path = File::Spec->catfile($self->repo_root, 'bin', $name);
    die "mimesis script not found: $path\n" unless -f $path;
    return $path;
}

sub python_path {
    my ($self) = @_;
    return $self->{python} if $self->{python};

    my @candidates;
    push @candidates, $ENV{FROBNITZ_PYTHON} if $ENV{FROBNITZ_PYTHON};
    push @candidates, $ENV{MIMESIS_PYTHON}  if $ENV{MIMESIS_PYTHON};
    push @candidates, File::Spec->catfile($self->repo_root, '.venv', 'bin', 'python');
    push @candidates, File::Spec->catfile($self->repo_root, 'venv', 'bin', 'python');
    if ($ENV{HOME}) {
        push @candidates, File::Spec->catfile($ENV{HOME}, '.venvs', 'frobnitz', 'bin', 'python');
    }
    push @candidates, 'python3';

    for my $path (@candidates) {
        return $path if $path eq 'python3' || -x $path;
    }
    die "No Python interpreter found (set FROBNITZ_PYTHON).\n";
}

sub _resolve {
    my ($self, $path) = @_;
    return $path if File::Spec->file_name_is_absolute($path);
    return File::Spec->catfile($self->repo_root, $path);
}

sub _run {
    my ($self, $script, @args) = @_;
    my $python = $self->python_path;
    my $root   = $self->repo_root;
    my $lib    = File::Spec->catdir($root, 'lib');

    my $old_cwd = getcwd();
    local $ENV{PYTHONPATH} =
        (defined $ENV{PYTHONPATH} && length $ENV{PYTHONPATH})
        ? "$lib:$ENV{PYTHONPATH}"
        : $lib;

    chdir $root or die "chdir $root: $!\n";
    my ($output, $error);
    eval {
        $output = capturex($python, $self->script_path($script), @args);
        1;
    } or $error = $@;
    chdir $old_cwd or die "chdir $old_cwd: $!\n";

    die $error if $error;
    return $output;
}

sub _last_path {
    my ($self, $output) = @_;
    my @lines = grep { /\S/ } split /\r?\n/, (defined $output ? $output : '');

    for my $line (reverse @lines) {
        $line =~ s/^\s+|\s+$//g;
        my $path = $self->_resolve($line);
        return $path if $line =~ /\.(?:mp4|mkv|webm|mov|avi|flv|m4v|wmv|ogv)$/i
            && -f $path;
    }
    for my $line (reverse @lines) {
        $line =~ s/^\s+|\s+$//g;
        my $path = $self->_resolve($line);
        return $path if -f $path;
    }
    return undef;
}

sub download {
    my ($self, $url) = @_;
    die "No hyperlink provided.\n" unless defined $url && length $url;

    my $output = $self->_run('call_download.py', $url);
    my $file   = $self->_last_path($output);
    die "No video filename found in download output:\n$output\n" unless $file;
    return $file;
}

sub fetch_primary_image {
    my ($self, $article_url, $out_dir) = @_;
    die "No article URL provided.\n"
        unless defined $article_url && length $article_url;

    my @args = ('fetch_primary_image.py', $article_url);
    push @args, '--out', $self->_resolve($out_dir) if defined $out_dir && length $out_dir;

    my $output = $self->_run(@args);
    my %info;
    for my $line (split /\r?\n/, (defined $output ? $output : '')) {
        next unless $line =~ /^([a-z0-9_]+)\t(.*)$/;
        $info{$1} = $2;
    }

    die "Image fetch produced no path:\n$output\n"
        unless $info{path} && -f $self->_resolve($info{path});
    $info{path} = $self->_resolve($info{path});
    return \%info;
}

sub add_watermark {
    my ($self, $input_video) = @_;
    die "Input video file not provided.\n"
        unless defined $input_video && length $input_video;

    my $output = $self->_run('call_watermark.py', $self->_resolve($input_video));
    my $file   = $self->_last_path($output);
    die "No output filename found in watermark output:\n$output\n" unless $file;
    return $file;
}

sub add_basic_captions {
    my ($self, $input_video) = @_;
    die "Input video file not provided.\n"
        unless defined $input_video && length $input_video;

    return $self->_run('call_captions.py', $self->_resolve($input_video));
}

sub make_clips {
    my ($self, $input_video, $clips_file) = @_;
    die "Input video file not provided.\n"
        unless defined $input_video && length $input_video;
    die "Clips file not provided.\n"
        unless defined $clips_file && length $clips_file;

    return $self->_run(
        'call_clips.py',
        $self->_resolve($input_video),
        $self->_resolve($clips_file),
    );
}

sub call_dispatch {
    my ($self, $url) = @_;
    die "URL file not provided.\n" unless defined $url && length $url;
    return $self->_run('dispatch.py', $url);
}

sub continue_tasks {
    my ($self, $input_video) = @_;
    die "Input video file not provided.\n"
        unless defined $input_video && length $input_video;
    return $self->_run('continue_tasks.py', $self->_resolve($input_video));
}

sub verify_file {
    my ($self, $file_path) = @_;
    die "File path not provided.\n" unless defined $file_path && length $file_path;

    my $abs_path = abs_path($file_path) // $file_path;
    if (-e $abs_path) {
        print "File exists: $abs_path\n";
        print "File size: ", (-s $abs_path), " bytes\n";
        print "File permissions: ", sprintf("%04o", (stat($abs_path)->mode & 07777)), "\n";
        print "Last modified: ",
            strftime("%Y-%m-%d %H:%M:%S", localtime(stat($abs_path)->mtime)), "\n";
        print "Owner UID: ", stat($abs_path)->uid,
            ", Group GID: ", stat($abs_path)->gid, "\n";
        return 1;
    }

    print "File does not exist: $abs_path\n";
    return 0;
}

1;

__END__

=head1 NAME

Acme::Frobnitz - Perl harness for the mimesis Python media pipeline

=head1 SYNOPSIS

    use Acme::Frobnitz;

    my $f = Acme::Frobnitz->new;
    my $file = $f->download('https://www.youtube.com/watch?v=...');
    my $watermarked = $f->add_watermark($file);

=head1 DESCRIPTION

Restores the Perl harness that originally drove the shared frobnitz/mimesis
Python entrypoints. It resolves the repository from its own location, picks a
Python interpreter (C<FROBNITZ_PYTHON>, a local C<.venv>, C<~/.venvs/frobnitz>,
or C<python3>), and runs the scripts in F<bin/> from the repository root.

=head1 METHODS

=over 4

=item B<new>(%args)

Constructor. Optional C<python> overrides the interpreter.

=item B<repo_root>()

Absolute path to the mimesis repository.

=item B<script_path>(I<name>)

Absolute path to a script in F<bin/>.

=item B<python_path>()

Interpreter selected for the Python entrypoints.

=item B<download>(I<url>)

Download a URL; returns the path of the media file.

=item B<fetch_primary_image>(I<article_url> [, I<out_dir>])

Fetch the article's C<og:image> (or C<twitter:image>), verify it decodes,
and return a hashref with path, URL, SHA256, content type and dimensions.

=item B<add_watermark>(I<input_video>)

Watermark a video; returns the output path.

=item B<add_basic_captions>(I<input_video>)

Run the captions entrypoint.

=item B<make_clips>(I<input_video>, I<clips_file>)

Run the clips entrypoint.

=item B<call_dispatch>(I<url>)

Run the dispatch entrypoint.

=item B<continue_tasks>(I<input_video>)

Run the task-continue entrypoint.

=item B<verify_file>(I<path>)

Return true when the path exists; prints size, mode, mtime, owner.

=back

=head1 AUTHOR

Perl Gonzales

=head1 LICENSE

Artistic 2.0.

=cut
