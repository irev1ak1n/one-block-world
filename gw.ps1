# Gradle must run on JDK 25 (Fabric Loom requirement).
$env:GRADLE_USER_HOME = Join-Path $PSScriptRoot '.gradle-home'
# Reuse downloaded dependencies from a sibling project without writing to it.
$ro = 'D:\random-block-world\.gradle-home\caches'
if ((Test-Path $ro) -and -not $env:GRADLE_RO_DEP_CACHE) { $env:GRADLE_RO_DEP_CACHE = $ro }
if (-not $env:JAVA_HOME -or $env:JAVA_HOME -notmatch '25') {
    $jdk = 'D:\random-block-world\.jdks\jdk-25.0.5.1+2'
    if (Test-Path $jdk) { $env:JAVA_HOME = $jdk }
}
& (Join-Path $PSScriptRoot 'gradlew.bat') @args
exit $LASTEXITCODE
