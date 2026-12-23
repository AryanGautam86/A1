# A small app for the tests: hidden off-screen, and it never takes the focus.
Add-Type -AssemblyName System.Windows.Forms
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
using System.Windows.Forms;
public class Quiet : Form {
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= 0x08000080; return p; } }
}
'@
$f = New-Object Quiet
$f.Text = 'A1 test app'; $f.StartPosition = 'Manual'; $f.Left = -3000; $f.Top = 0; $f.Width = 500; $f.Height = 500
function Add($type, $name, $top, $text) {
  $c = New-Object "System.Windows.Forms.$type"; if ($name) { $c.AccessibleName = $name }; $c.Top = $top; $c.Width = 300; $c.Text = $text
  $f.Controls.Add($c); $c }
$log = Add Label $null 0 'nothing yet'
foreach ($n in 'Save', 'Send', 'Pay now') {
  $b = Add Button $null (30 + 30 * $f.Controls.Count) $n
  $b.Add_Click({ $log.Text = 'pressed ' + $this.Text }) }
$null = Add TextBox 'File name' 170 'old name.txt'
$p = Add TextBox 'Account password' 200 'hunter2'; $p.UseSystemPasswordChar = $true
$m = Add RichTextBox 'Empty note' 240 ''; $m.Height = 60
$m = Add RichTextBox 'Old note' 310 "my own words`nline two"; $m.Height = 60
$d = Add Button $null 380 'New'
$d.Add_Click({ [void][System.Windows.Forms.MessageBox]::Show('question', 'Dialog') })
[System.Windows.Forms.Application]::Run($f)
