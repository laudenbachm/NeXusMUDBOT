<?php
/**
 * MUDBot Web Terminal - Data Endpoint
 * Returns the latest lines from webterm.log as JSON.
 *
 * GET /mudbot/data.php          — returns last 200 lines
 * GET /mudbot/data.php?since=N  — returns only lines after line N
 *
 * Created with Love <3 by Mark Laudenbach in Iowa USA!
 */

header('Content-Type: application/json');
header('Cache-Control: no-cache');

$logfile   = '/home/mb1/mudbot/webterm.log';
$max_lines = 200;
$since     = isset($_GET['since']) ? max(0, (int)$_GET['since']) : 0;

if (!file_exists($logfile)) {
    echo json_encode(['lines' => [], 'total' => 0, 'from' => 0]);
    exit;
}

$lines = file($logfile, FILE_IGNORE_NEW_LINES);
$total = count($lines);

if ($since > 0 && $since <= $total) {
    // Return only new lines since the last fetch
    $slice = array_slice($lines, $since);
    $from  = $since;
} else {
    // First load — return last N lines
    $slice = array_slice($lines, -$max_lines);
    $from  = max(0, $total - $max_lines);
}

echo json_encode([
    'lines' => array_values($slice),
    'total' => $total,
    'from'  => $from,
]);
