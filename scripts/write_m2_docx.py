from pathlib import Path
import json,statistics
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT

REPO=Path(__file__).resolve().parents[1]
E=REPO/'evidence/m2'
summary=json.loads((E/'summary.json').read_text())
rows=[json.loads((E/f'{a}-run{i}.json').read_text()) for a in ['amd64','arm64'] for i in range(1,4)]
d=Document();sec=d.sections[0]
sec.top_margin=sec.bottom_margin=Inches(.7);sec.left_margin=sec.right_margin=Inches(.75)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2']:
 st=d.styles[name];st.font.name='Calibri';st.font.color.rgb=RGBColor(0,0,0)
d.styles['Normal'].font.size=Pt(10.5)
d.styles['Normal'].paragraph_format.space_after=Pt(7)
d.styles['Normal'].paragraph_format.line_spacing=1.07
d.styles['Title'].font.size=Pt(28)
d.styles['Heading 1'].font.size=Pt(20)
d.styles['Heading 2'].font.size=Pt(12)
f=sec.footer.paragraphs[0];f.alignment=2;f.add_run('ZunoOS M2 verification  |  ')
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');f._p.append(field)
def p(text):d.add_paragraph(text)
def h(text):d.add_heading(text,2)
def page(text):d.add_page_break();d.add_heading(text,1)
def table(headers,records,widths):
 t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 for col,w in zip(t.columns,widths):col.width=Inches(w)
 for c,x in zip(t.rows[0].cells,headers):c.text=str(x)
 repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
 for record in records:
  for c,x in zip(t.add_row().cells,record):c.text=str(x)
 for i,row in enumerate(t.rows):
  keep=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(keep)
  for j,(c,w) in enumerate(zip(row.cells,widths)):
   c.width=Inches(w);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   tc=c._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right']:
    border=OxmlElement('w:'+edge);border.set(qn('w:val'),'single');border.set(qn('w:sz'),'4');border.set(qn('w:color'),'D9D9D9');borders.append(border)
   tc.append(borders);shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'DCE6EF' if i==0 else ('F4F6F8' if i%2==0 else 'FFFFFF'));tc.append(shade)
   margin=OxmlElement('w:tcMar')
   for edge in ['top','bottom','left','right']:
    v=OxmlElement('w:'+edge);v.set(qn('w:w'),'90');v.set(qn('w:type'),'dxa');margin.append(v)
   tc.append(margin)
   for para in c.paragraphs:
    para.paragraph_format.space_after=Pt(2);para.paragraph_format.line_spacing=1.02
    if j>0:para.alignment=1
    for run in para.runs:run.font.size=Pt(9.5);run.bold=i==0
 d.add_paragraph().paragraph_format.space_after=Pt(0)
def stat(arch,key):
 x=summary[arch][key];return f"{x['median']:.2f} ({x['min']:.2f} to {x['max']:.2f})"
def metric(arch,key):
 return statistics.median(statistics.median(s[key] for s in r['samples']) for r in rows if r['arch']==arch)
def rowmetric(arch,key):return statistics.median(r[key] for r in rows if r['arch']==arch)

logo=REPO/'assets/branding/zunoos-symbol-preview.png'
if logo.exists():
 logo_paragraph=d.add_paragraph()
 shape=logo_paragraph.add_run().add_picture(str(logo),width=Inches(.6))
 shape._inline.docPr.set('descr','ZunoOS ribbon symbol supplied by the user')
d.add_paragraph('ZunoOS Memory and Boot Verification','Title')
d.add_paragraph('M2 console baseline for x86 64 and ARM64','Subtitle')
p('12 November 2026  |  Verified QEMU results')
p('M2 establishes a repeated, settled console baseline for ZunoOS on both architectures. Six measured boots passed the identity, timing, memory stability and failed-service checks after the measurement issues described in this report were corrected.')
h('Headline results')
p('Median (observed minimum to maximum), across three measured boots per architecture. Each RAM result is the median of three settled snapshots.')
table(['Architecture','RAM estimate MiB','Console target seconds'],[(label,stat(a,'idle_memory_mib'),stat(a,'console_target_seconds')) for a,label in [('amd64','x86-64'),('arm64','ARM64')]],[1.3,2.7,2.7])
h('Acceptance scope')
p('The results cover a console prototype using QEMU software emulation with 1024 MiB configured guest RAM and two virtual CPUs. Firmware, bootloader, graphical desktop, application workloads and physical devices are outside this measurement. No minimum hardware requirement or Intel-versus-ARM hardware comparison is established.')
h('Evidence volume')
p('The accepted cohort contains two excluded warm-up boots, six measured boots and eighteen settled RAM snapshots. One post-window PSS scan was collected per boot. The rejected initial attempt and development pilot are preserved separately and contribute no headline figures.')
h('OS name')
p('Current OS metadata, image labels and build tooling use ZunoOS. Earlier M0 and M1 evidence retains its former working name for provenance. The project remains on the approved minimal Debian foundation with C++ and Rust for first-party platform development.')

page('1 Boot timing and test environment')
p('These are three different timing observations. Values below are medians with observed ranges, in seconds.')
table(['Timing point','x86-64','ARM64'],[(label,stat('amd64',key),stat('arm64',key)) for label,key in [('Console target','console_target_seconds'),('Startup finished','startup_finish_seconds'),('Host readiness','ready_host_seconds')]],[1.65,2.525,2.525])
h('Definitions')
p('Console target is the activation timestamp of multi-user.target, relative to the guest monotonic boot origin. Startup finished is the systemd manager finish timestamp. Host readiness is the wall time from starting QEMU to receipt of the readiness marker, polled at 50 ms. It includes emulator launch and telemetry delivery; payload checksum time is excluded.')
p('The collector starts through a timer after the console target, using a simple service. Its 60-second settling wait therefore stays outside startup completion. Reaching the console target does not establish application or GUI readiness.')
h('Fixed configuration')
table(['Setting','Value'],[('Host','Apple M2 Max, 12 logical CPUs, 32 GiB RAM, macOS ARM64'),('Emulator','QEMU 11.1.2, TCG software emulation'),('x86-64 fixture','q35 machine, CPU max, 2 vCPUs, 1024 MiB RAM'),('ARM64 fixture','virt machine, CPU cortex-a72, 2 vCPUs, 1024 MiB RAM'),('Boot and devices','Direct kernel/initramfs; virtio block; serial console; network disabled'),('Disk and cache','Snapshot mode; host caches retained and warmed by checksum reads')],[1.5,5.2])
p('The builder was stopped before the suite. Architectures alternated sequentially. Host load averages were recorded, but unrelated host workloads were not controlled. These fresh guest boots with warm host caches do not model physical cold-power-on performance.')

page('2 Settled memory measurements')
p('After readiness, each guest waits 60 seconds, then emits three RAM and CPU-counter snapshots at least five seconds apart. One PSS scrape follows the complete RAM window. This order avoids expensive process scraping between the RAM observations.')
fields=[('Kernel reported total MiB','total_mib'),('Available RAM MiB','available_mib'),('RAM used estimate MiB','used_estimate_mib'),('Cache proxy MiB','cache_proxy_mib'),('Selected kernel counters MiB','selected_kernel_mib'),('Slab MiB','slab_mib')]
records=[(label,f"{metric('amd64',key):.2f}",f"{metric('arm64',key):.2f}") for label,key in fields]
records.append(('Configured minus available MiB',f"{1024-metric('amd64','available_mib'):.2f}",f"{1024-metric('arm64','available_mib'):.2f}"))
records.append(('Readable process PSS MiB',f"{rowmetric('amd64','process_pss_mib'):.2f}",f"{rowmetric('arm64','process_pss_mib'):.2f}"))
table(['Metric','x86-64','ARM64'],records,[2.9,1.9,1.9])
h('Accounting rules')
p('RAM used estimate is MemTotal minus MemAvailable, converted to MiB. MemTotal excludes guest-reserved RAM. Configured minus available also includes that excluded amount; it is a budget view, not a claim every unavailable page is allocated. Cache proxy is Cached plus SReclaimable minus Shmem. Selected kernel counters are SUnreclaim plus KernelStack plus PageTables. The latter counters do not cover every kernel allocation. These diagnostics overlap and must not be added to reconstruct total RAM.')
p('PSS apportions shared pages across processes. It sums successfully read smaps_rollup entries and excludes skipped kernel or transient entries; a complete per-process census is not claimed. The raw records include mapped and skipped counts. Each snapshot includes the small collector process.')
max_drift=max(max(s['used_estimate_mib'] for s in r['samples'])-min(s['used_estimate_mib'] for s in r['samples']) for r in rows)
p(f'The largest within-boot RAM range in the accepted cohort was {max_drift:.2f} MiB, below the unchanged 5 MiB stability gate. Three boots per architecture provide an observed range, not tail-latency estimates or a confidence interval.')
p('CPU idle plus I/O-wait counters cover the instrumented RAM window. They are available in the raw records as diagnostics and do not establish idle watts, thermal behavior or battery life.')

page('3 Issues resolved and individual runs')
h('Measurement corrections')
p('The M1 checkpoint ran before full console startup and its elapsed figure combined startup with evidence collection. M2 moves the collector after the console target and records boot-stage timestamps separately from measurement wall time.')
p('The development pilot exposed split key/value lines in journald. Single printf calls now emit complete records. Both corrected image filesystems passed read-only checks, and exported payload hashes were verified.')
p('A shared-folder export stalled. A localhost-only transfer replaced the incomplete copy and passed checksum verification. The exact shared-folder stall cause remains unestablished; the verified workaround closes the transfer and stops the builder before testing.')
p('The initial full attempt failed the 5 MiB RAM stability gate on its final x86-64 boot: the estimate rose 6.4 MiB after a PSS scrape. PSS collection was moved after all RAM snapshots, and the entire cohort was rerun. The rejected attempt is preserved under evidence/m2-attempt1.')
p('The final audit also found missing boot-time fsck support. The images now include e2fsprogs, explicitly declare the target root as ext4, and regenerate initramfs after fstab is written. Build gates check the dispatcher and ext4 checker, and the measurement parser rejects the skipped-fsck warning. Both architectures were rebuilt and the entire cohort rerun; pre-fix data is preserved under evidence/m2-before-fsck.')
h('Measured runs')
table(['Target','Run','Console s','Host ready s','RAM MiB','PSS MiB'],[(('x86-64' if r['arch']=='amd64' else 'ARM64'),r['label'],f"{r['console_target_seconds']:.3f}",f"{r['ready_host_seconds']:.3f}",f"{r['idle_memory_mib']:.3f}",f"{r['process_pss_mib']:.3f}") for r in rows],[1.05,.65,1.15,1.25,1.3,1.3])
p('Every accepted run had an empty failed-unit report at the final checkpoint. No kernel parameters, OS packages or system services were removed to reduce the figures. Filesystem checking and the supplied branding are included in the final images.')

page('4 Evidence and reproduction')
h('Verification record')
p('The source archive includes raw serial logs, verifier logs, per-boot JSON, image hashes, package inventories, environment settings and source provenance. Analysis rechecks log hashes and derives each record again from the raw serial data before summarizing it. Host readiness values are checked against the runner output.')
p('Eight Rust tests and nine analysis tests pass. They cover architecture and identity mismatches, failed units, corrupt payloads, unsafe manifests, incomplete data, early samples, unstable RAM and PSS mixed into the RAM window. Formatting and Clippy checks are recorded. The collector and analysis scripts are development tooling; first-party platform development remains C++ and Rust.')
h('Reproducing a fresh cohort')
p('Create and verify the two fixture directories build/m2-arm64 and build/m2-amd64 using the source build instructions. Build the release zuno runner. Use a fresh evidence directory because the suite refuses to overwrite existing records.')
p('python3 scripts/measure.py run --output evidence/m2-repeat')
p('python3 scripts/measure.py summarize --output evidence/m2-repeat')
p('The accepted report uses evidence/m2. scripts/write_m2_report.py regenerates its Markdown tables from validated records. runs.csv provides the six measured runs; summary.json holds the median and range statistics. Raw disks and compiler outputs are excluded from the source archive.')
h('Limits and next milestone')
p('Package inventories record every installed version. Each image allocates a 1536 MiB raw ext4 file. That allocation is not a minimum installation size. Desktop memory budgets, hardware drivers, Windows application support and mobile behavior remain unverified at M2. M3 should measure the incremental cost of graphics and the shell against this console baseline.')
h('Metric references')
p('Linux 6.12 proc filesystem documentation')
p('https://www.kernel.org/doc/html/v6.12/filesystems/proc.html')
p('Debian systemd analyze documentation')
p('https://manpages.debian.org/trixie/systemd/systemd-analyze.1.en.html')
for style in d.styles:
 for border in list(style.element.iter(qn('w:pBdr'))):border.getparent().remove(border)
d.core_properties.title='ZunoOS M2 Memory and Boot Verification'
d.core_properties.author=''
out=REPO.parent/'ZunoOS_M2_Verified_Results.docx';d.save(out);print(out)
