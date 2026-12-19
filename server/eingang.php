<?php
// wazan inbox: takes reports and scan parts that the app encrypted for the project lead (age).
// It stores ciphertext only and lists nothing; the lead fetches the files with scp and decrypts them.
header('Content-Type: text/plain; charset=utf-8');
if ($_SERVER['REQUEST_METHOD'] !== 'POST') { http_response_code(405); exit; }
$basis = __DIR__ . '/eingang';
if (!is_dir($basis)) { mkdir($basis, 0700, true); }
$daten = file_get_contents('php://input', false, null, 0, 8 * 1024 * 1024 + 1);
if ($daten === false || strlen($daten) === 0 || strlen($daten) > 8 * 1024 * 1024) { http_response_code(413); exit; }
// total space the inbox may take (the lead empties it with scp after each fetch)
$gesamt = 0;
foreach (new RecursiveIteratorIterator(new RecursiveDirectoryIterator($basis, FilesystemIterator::SKIP_DOTS)) as $f) {
    $gesamt += $f->getSize();
}
if ($gesamt + strlen($daten) > 8 * 1024 * 1024 * 1024) { http_response_code(507); exit; }
$name = gmdate('Ymd\THis') . '-' . bin2hex(random_bytes(6));
$id = $_SERVER['HTTP_X_EINREICHUNG'] ?? '';
$teil = $_SERVER['HTTP_X_TEIL'] ?? '';
if ($id !== '') {
    // part i of n of a submitted scan
    if (!preg_match('/^[0-9a-f]{16}$/', $id) || !preg_match('/^(\d{1,4})\/(\d{1,4})$/', $teil, $t) || (int)$t[1] >= (int)$t[2]) {
        http_response_code(400); exit;
    }
    if ((int)$t[1] === 0 && strncmp($daten, "age-encryption.org/v1\n", 22) !== 0) { http_response_code(400); exit; }
    $ordner = "$basis/scans/$id";
    if (!is_dir($ordner)) { mkdir($ordner, 0700, true); }
    if (count(glob("$basis/scans/*", GLOB_ONLYDIR)) > 200) { http_response_code(503); exit; }
    file_put_contents(sprintf('%s/%04d-%04d.teil', $ordner, (int)$t[1], (int)$t[2]), $daten, LOCK_EX);
} else {
    // a report: small and encrypted
    if (strlen($daten) > 65536 || strncmp($daten, "age-encryption.org/v1\n", 22) !== 0) { http_response_code(400); exit; }
    if (count(glob("$basis/*.age")) > 5000) { http_response_code(503); exit; }
    file_put_contents("$basis/$name.age", $daten, LOCK_EX);
}
http_response_code(201);
echo "ok";
