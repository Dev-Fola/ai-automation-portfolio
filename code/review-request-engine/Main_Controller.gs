/*****************************************************************************
 * REVIEW REQUEST ENGINE — Main_Controller.gs
 * Early version (v1). The production version added a 2-hour cancel
 * window, 3-layer usage caps, white-label branding and agency cloning.
 * Stack: Google Sheets (DB) + GAS (Engine) + Claude API (AI) + Gmail (Send)
 * Compliance: Anti-Gating + Staff Privacy Wall + FCC 1-to-1 + FTC + Auto-Shred
 * Configuration: set ANTHROPIC_API_KEY in Script Properties.
 *
 * Retrieval (added Nov 2026): review responses are grounded in the business's
 * own owner-approved past responses. See code/review-request-engine/retrieval/
 * for the Python version, tests and evaluation.
 *****************************************************************************/

var CLAUDE_MODEL = 'claude-sonnet-4-5';
var CLAUDE_API_URL = 'https://api.anthropic.com/v1/messages';
var SHRED_DAYS = 30;
var REVIEW_LANDING_BASE = 'https://example.com/r/';
var FROM_EMAIL = 'reviews@example.com';

function getClaudeKey_() {
  return PropertiesService.getScriptProperties().getProperty('ANTHROPIC_API_KEY');
}

function ss_() {
  return SpreadsheetApp.getActiveSpreadsheet();
}

function bootstrap() {
  var ss = ss_();
  var schema = {
    'DB_Clients': ['Client_ID','Brand_Name','Industry','SEO_Keywords','City','SMTP_Email','HITL_Mode'],
    'DB_Jobs': ['Job_ID','Client_ID','Cust_Name','Cust_Email','Service_Type','Tech_Name','Status','Sent_Date','Consent_Timestamp','Consent_IP'],
    'Settings_Personas': ['Industry','Tone','Keyword_Strategy','Forbidden_Phrases'],
    'Archive_Log': ['Job_ID','Star_Rating','AI_Response_Draft','Final_Post_Status','Shred_Date','Retrieved_Job_IDs']
  };
  Object.keys(schema).forEach(function(name) {
    var sh = ss.getSheetByName(name);
    if (!sh) sh = ss.insertSheet(name);
    sh.clear();
    sh.getRange(1, 1, 1, schema[name].length)
      .setValues([schema[name]])
      .setFontWeight('bold')
      .setBackground('#1a73e8')
      .setFontColor('#ffffff');
    sh.setFrozenRows(1);
  });
  var dflt = ss.getSheetByName('Sheet1');
  if (dflt && ss.getSheets().length > 1) ss.deleteSheet(dflt);
  seedPersonas_();
  Logger.log('Bootstrap done');
}

function seedPersonas_() {
  var ss = ss_();
  var sh = ss.getSheetByName('Settings_Personas');
  var rows = [
    ['Roofing','Confident, blue-collar, results-driven. Mentions storm/insurance work naturally.','INJECT: service+city, storm damage roofing city, city roof replacement. NEVER mention tech name.','best roofer, cheap roof, technician name, employee name'],
    ['MedSpa','Polished, luxurious, wellness-forward. Emphasizes results + experience.','INJECT: service+city, city medspa, best service city. NEVER mention injector name.','doctor name, nurse name, guaranteed results, FDA'],
    ['PI Law','Authoritative, empathetic, justice-oriented. Confidence without bravado.','INJECT: service attorney city, city personal injury lawyer. NEVER mention attorney name.','attorney name, guaranteed win, settlement amount, won my case for $'],
    ['HVAC','Trustworthy, practical, neighborly. Speed + reliability emphasis.','INJECT: service+city, city AC repair, emergency HVAC city. NEVER mention tech name.','best HVAC, cheap repair, technician name']
  ];
  sh.getRange(2, 1, rows.length, 4).setValues(rows);
}

function installTriggers() {
  ScriptApp.getProjectTriggers().forEach(function(t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('s1_processReadyJobs').timeBased().everyHours(1).create();
  ScriptApp.newTrigger('autoShredder').timeBased().atHour(2).everyDays(1).create();
  Logger.log('Triggers installed');
}

function s1_processReadyJobs() {
  var ss = ss_();
  var jobs = ss.getSheetByName('DB_Jobs');
  var clients = ss.getSheetByName('DB_Clients');
  var data = jobs.getDataRange().getValues();
  var headers = data[0];
  var clientData = clients.getDataRange().getValues();
  var clientHeaders = clientData[0];
  var clientMap = {};
  for (var i = 1; i < clientData.length; i++) {
    var r = clientData[i];
    var cid = r[clientHeaders.indexOf('Client_ID')];
    if (cid) clientMap[cid] = {
      brand:    r[clientHeaders.indexOf('Brand_Name')],
      industry: r[clientHeaders.indexOf('Industry')],
      keywords: r[clientHeaders.indexOf('SEO_Keywords')],
      city:     r[clientHeaders.indexOf('City')],
      smtp:     r[clientHeaders.indexOf('SMTP_Email')],
      hitl:     r[clientHeaders.indexOf('HITL_Mode')]
    };
  }
  for (var j = 1; j < data.length; j++) {
    var row = data[j];
    var status = row[headers.indexOf('Status')];
    var email  = row[headers.indexOf('Cust_Email')];
    if (status !== 'Ready' || !email) continue;
    var c = clientMap[row[headers.indexOf('Client_ID')]];
    if (!c) { Logger.log('No client for row ' + (j+1)); continue; }
    var jobId      = row[headers.indexOf('Job_ID')];
    var reviewUrl  = REVIEW_LANDING_BASE + jobId;
    var custName   = row[headers.indexOf('Cust_Name')];
    var serviceType = row[headers.indexOf('Service_Type')];
    var subject    = 'Quick favor from ' + c.brand + '?';
    var body       = buildNeutralEmail_(c, custName, serviceType, reviewUrl);
    try {
      GmailApp.sendEmail(email, subject, '', {
        htmlBody: body,
        name: c.brand,
        from: FROM_EMAIL,
        replyTo: c.smtp
      });
      jobs.getRange(j+1, headers.indexOf('Status')+1).setValue('Sent');
      jobs.getRange(j+1, headers.indexOf('Sent_Date')+1).setValue(new Date());
      Logger.log('Sent to ' + email + ' for job ' + jobId);
    } catch(e) {
      Logger.log('S1 fail row ' + (j+1) + ': ' + e.message);
      jobs.getRange(j+1, headers.indexOf('Status')+1).setValue('Error');
    }
  }
}

function buildNeutralEmail_(client, custName, serviceType, reviewUrl) {
  var first = custName ? 'Hi ' + custName.split(' ')[0] + ',' : 'Hi there,';
  return '<div style="font-family:Arial,sans-serif;max-width:560px;margin:0 auto;padding:20px;color:#222">'
    + '<p>' + first + '</p>'
    + '<p>Thank you for choosing <strong>' + client.brand + '</strong> for your ' + serviceType + '. Your feedback helps us improve.</p>'
    + '<p>Please choose whichever option feels right:</p>'
    + '<table width="100%" cellpadding="0" cellspacing="0" style="margin:24px 0"><tr>'
    + '<td width="48%" align="center" style="padding:14px;border:1px solid #ddd;border-radius:8px">'
    + '<a href="' + reviewUrl + '?path=public" style="display:block;text-decoration:none;color:#1a73e8;font-weight:bold;font-size:15px">Share Publicly</a>'
    + '<div style="font-size:12px;color:#666;margin-top:6px">Post a public review</div></td>'
    + '<td width="4%"></td>'
    + '<td width="48%" align="center" style="padding:14px;border:1px solid #ddd;border-radius:8px">'
    + '<a href="' + reviewUrl + '?path=private" style="display:block;text-decoration:none;color:#1a73e8;font-weight:bold;font-size:15px">Send Private Feedback</a>'
    + '<div style="font-size:12px;color:#666;margin-top:6px">Goes directly to ownership</div></td>'
    + '</tr></table>'
    + '<p style="font-size:11px;color:#777;border-top:1px solid #eee;padding-top:12px;margin-top:24px">'
    + '<strong>Consent:</strong> By clicking above you consent to ' + client.brand + ' contacting you once regarding this feedback. '
    + 'Not shared with third parties. Reply STOP to opt out. PII auto-deleted ' + SHRED_DAYS + ' days after job completion.</p>'
    + '<p style="font-size:10px;color:#999;text-align:center;margin-top:8px">'
    + 'Drafted with AI assistance. Approved by ' + client.brand + '.</p>'
    + '</div>';
}

function doGet(e) {
  var jobId = (e.parameter && e.parameter.jobId) || ((e.pathInfo || '').split('/').pop());
  if (jobId) logConsent_(jobId, e);
  var html = '<!doctype html><html><head><title>Feedback</title>'
    + '<style>body{font-family:system-ui;max-width:520px;margin:60px auto;padding:24px;text-align:center}'
    + 'a{display:block;margin:14px 0;padding:16px;border:1px solid #ccc;border-radius:8px;text-decoration:none;color:#1a73e8;font-weight:600}'
    + '</style></head><body>'
    + '<h2>Thanks — pick the option that fits</h2>'
    + '<a href="?path=public&jobId=' + jobId + '">Leave a Public Review</a>'
    + '<a href="?path=private&jobId=' + jobId + '">Send Private Feedback</a>'
    + '<p style="font-size:11px;color:#888;margin-top:30px">Drafted with AI assistance.</p>'
    + '</body></html>';
  return HtmlService.createHtmlOutput(html);
}

function logConsent_(jobId, e) {
  var ss = ss_();
  var jobs = ss.getSheetByName('DB_Jobs');
  var data = jobs.getDataRange().getValues();
  var headers = data[0];
  var jobIdx       = headers.indexOf('Job_ID');
  var consentTsIdx = headers.indexOf('Consent_Timestamp');
  var consentIpIdx = headers.indexOf('Consent_IP');
  for (var i = 1; i < data.length; i++) {
    if (data[i][jobIdx] == jobId) {
      jobs.getRange(i+1, consentTsIdx+1).setValue(new Date());
      jobs.getRange(i+1, consentIpIdx+1).setValue((e.parameter && e.parameter.ip) || 'na');
      return;
    }
  }
}


// === RETRIEVAL (pure functions; mirrored in retrieval/src/retrieval.py) START ===
var RR_STOPWORDS = ("a about above after again against all am an and any are as at be because been before being below " +
  "between both but by can could did do does doing down during each few for from further had has have " +
  "having he her here hers herself him himself his how i if in into is it its itself just let me more " +
  "most my myself no nor not now of off on once only or other our ours ourselves out over own same she " +
  "should so some such than that that's the their theirs them themselves then there these they this " +
  "those through to too under until up very was we were what when where which while who whom why will " +
  "with would you your yours yourself yourselves us it's we're you're i'm we've").split(' ');
var RR_STOP = {};
RR_STOPWORDS.forEach(function(w) { RR_STOP[w] = true; });
var RR_FOOTER = /\s*Drafted with AI assistance\.[\s\S]*$/i;

function rrClean_(text) { return String(text || '').replace(RR_FOOTER, '').trim(); }

function rrTokenize_(text) {
  var m = String(text || '').toLowerCase().match(/[a-z0-9']+/g) || [];
  return m.filter(function(t) { return t.length > 1 && !RR_STOP[t]; });
}

function rrStarBand_(stars) { return stars <= 2 ? 'negative' : (stars == 3 ? 'neutral' : 'positive'); }

function rrVector_(tokens, idf) {
  var counts = {}, vec = {}, norm = 0, t;
  tokens.forEach(function(tok) { if (idf.hasOwnProperty(tok)) counts[tok] = (counts[tok] || 0) + 1; });
  for (t in counts) { vec[t] = (1 + Math.log(counts[t])) * idf[t]; norm += vec[t] * vec[t]; }
  norm = Math.sqrt(norm);
  if (!norm) return {};
  for (t in vec) vec[t] = vec[t] / norm;
  return vec;
}

// docs: [{jobId, stars, text}] -> index
function rrBuildIndex_(docs) {
  var tokenized = docs.map(function(d) { return rrTokenize_(d.text); });
  var df = {}, n = docs.length, idf = {};
  tokenized.forEach(function(toks) {
    var seen = {};
    toks.forEach(function(t) { if (!seen[t]) { seen[t] = true; df[t] = (df[t] || 0) + 1; } });
  });
  for (var t in df) idf[t] = Math.log((1 + n) / (1 + df[t])) + 1;
  return { docs: docs, idf: idf, vectors: tokenized.map(function(toks) { return rrVector_(toks, idf); }) };
}

// Top-k past responses, same star band first, then by score, then by Job_ID.
function rrQuery_(index, reviewText, stars, service, k) {
  var q = rrVector_(rrTokenize_((service || '') + ' ' + reviewText), index.idf);
  var band = rrStarBand_(stars);
  var scored = index.docs.map(function(d, i) {
    var v = index.vectors[i], score = 0;
    for (var t in q) score += q[t] * (v[t] || 0);
    return { jobId: d.jobId, stars: d.stars, text: d.text, score: score, other: rrStarBand_(d.stars) !== band };
  });
  scored.sort(function(a, b) {
    if (a.other !== b.other) return a.other ? 1 : -1;
    if (a.score !== b.score) return b.score - a.score;
    return a.jobId < b.jobId ? -1 : (a.jobId > b.jobId ? 1 : 0);
  });
  return scored.slice(0, k || 3).map(function(x) {
    return { jobId: x.jobId, stars: x.stars, text: x.text, score: Math.round(x.score * 10000) / 10000 };
  });
}

function rrExamplesSection_(examples) {
  if (!examples.length) return '';
  var lines = ['', 'EXAMPLES OF OUR PAST RESPONSES (approved by the owner).',
    'Match their voice, warmth and sign-off. Do NOT copy their sentences, and do NOT reuse their',
    'specific details (jobs, problems, dates). Respond only to the new review.'];
  examples.forEach(function(ex, i) { lines.push((i + 1) + '. (' + ex.stars + '-star review) "' + ex.text + '"'); });
  return lines.join('\n') + '\n';
}

function rrFormatForSheet_(examples) {
  return examples.map(function(e) { return e.jobId + ':' + e.score.toFixed(2); }).join('|');
}
// === RETRIEVAL (pure functions) END ===

// This client's owner-approved past responses from Archive_Log (joined to DB_Jobs by Job_ID).
function loadApprovedResponses_(clientId, jobsData) {
  var arch = ss_().getSheetByName('Archive_Log').getDataRange().getValues();
  var h = arch[0];
  var clientJobs = {};
  for (var i = 1; i < jobsData.length; i++) if (jobsData[i][1] == clientId) clientJobs[jobsData[i][0]] = true;
  var docs = [];
  for (var r = 1; r < arch.length; r++) {
    var status = String(arch[r][h.indexOf('Final_Post_Status')]).toLowerCase();
    var jobId = arch[r][h.indexOf('Job_ID')];
    if ((status === 'posted' || status === 'approved') && clientJobs[jobId]) {
      var text = rrClean_(arch[r][h.indexOf('AI_Response_Draft')]);
      if (text) docs.push({ jobId: String(jobId), stars: Number(arch[r][h.indexOf('Star_Rating')]), text: text });
    }
  }
  return docs;
}

function generateAIResponse(jobId, starRating, reviewText) {
  var ss = ss_();
  var jobs     = ss.getSheetByName('DB_Jobs').getDataRange().getValues();
  var clients  = ss.getSheetByName('DB_Clients').getDataRange().getValues();
  var personas = ss.getSheetByName('Settings_Personas').getDataRange().getValues();
  var job = null;
  for (var i = 1; i < jobs.length; i++) {
    if (jobs[i][0] == jobId) { job = jobs[i]; break; }
  }
  if (!job) return null;
  var client = null;
  for (var i = 1; i < clients.length; i++) {
    if (clients[i][0] == job[1]) { client = clients[i]; break; }
  }
  var persona = null;
  for (var i = 1; i < personas.length; i++) {
    if (personas[i][0] == client[2]) { persona = personas[i]; break; }
  }
  var systemPrompt = 'You write public review responses for "' + client[1] + '" (' + client[2] + ' in ' + client[4] + ').\n'
    + 'PERSONA: ' + persona[1] + '\n'
    + 'SEO STRATEGY: ' + persona[2] + '\n'
    + 'Target keywords: ' + client[3] + '\n'
    + 'Service: ' + job[4] + ' | City: ' + client[4] + '\n\n'
    + 'HARD RULES:\n'
    + '- NEVER mention staff, technician, attorney, or employee by name.\n'
    + '- Forbidden phrases: ' + persona[3] + '\n'
    + '- Naturally weave "' + job[4] + ' in ' + client[4] + '" into response.\n'
    + '- Under 60 words. No AI references. End with community-focused close.\n';
  var examples = rrQuery_(rrBuildIndex_(loadApprovedResponses_(job[1], jobs)), reviewText, starRating, job[4], 3);
  systemPrompt += rrExamplesSection_(examples) + 'Output ONLY the response text. No preamble.';
  var payload = JSON.stringify({
    model: CLAUDE_MODEL,
    max_tokens: 400,
    system: systemPrompt,
    messages: [{ role: 'user', content: 'Customer left a ' + starRating + '-star review: "' + reviewText + '". Draft our public response.' }]
  });
  var resp = UrlFetchApp.fetch(CLAUDE_API_URL, {
    method: 'post',
    contentType: 'application/json',
    headers: { 'x-api-key': getClaudeKey_(), 'anthropic-version': '2023-06-01' },
    payload: payload,
    muteHttpExceptions: true
  });
  var json = JSON.parse(resp.getContentText());
  var text = (json.content && json.content[0] && json.content[0].text) || '[AI error: ' + resp.getContentText() + ']';
  var draft = text + '\n\nDrafted with AI assistance. Approved by ' + client[1] + '.';
  ss.getSheetByName('Archive_Log').appendRow([jobId, starRating, draft, 'Pending_HITL', new Date(Date.now() + SHRED_DAYS * 86400000), rrFormatForSheet_(examples)]);
  Logger.log('AI draft generated for job ' + jobId + ' | grounded on: ' + (rrFormatForSheet_(examples) || 'none'));
  return draft;
}

function autoShredder() {
  var ss = ss_();
  var jobs = ss.getSheetByName('DB_Jobs');
  var data = jobs.getDataRange().getValues();
  var headers  = data[0];
  var sentIdx  = headers.indexOf('Sent_Date');
  var nameIdx  = headers.indexOf('Cust_Name');
  var emailIdx = headers.indexOf('Cust_Email');
  var cutoff   = new Date(Date.now() - SHRED_DAYS * 86400000);
  var count    = 0;
  for (var i = 1; i < data.length; i++) {
    var sent = data[i][sentIdx];
    if (!sent || !(sent instanceof Date)) continue;
    if (sent > cutoff) continue;
    if (data[i][emailIdx] === '[SHREDDED]') continue;
    jobs.getRange(i+1, nameIdx+1).setValue('[SHREDDED]');
    jobs.getRange(i+1, emailIdx+1).setValue('[SHREDDED]');
    count++;
  }
  Logger.log('Shredder: wiped PII from ' + count + ' rows');
}

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Review Engine')
    .addItem('Bootstrap Database', 'bootstrap')
    .addItem('Run S1 Now', 's1_processReadyJobs')
    .addItem('Run Shredder Now', 'autoShredder')
    .addToUi();
}
