import java.io.*;
import java.util.List;
import org.jf.dexlib2.Opcode;
import org.jf.dexlib2.dexbacked.DexBackedDexFile;
import org.jf.dexlib2.iface.*;
import org.jf.dexlib2.iface.instruction.*;
import org.jf.dexlib2.iface.instruction.formats.*;
import org.jf.dexlib2.iface.reference.MethodReference;
import org.jf.dexlib2.immutable.ImmutableClassDef;
import org.jf.dexlib2.immutable.instruction.*;
import org.jf.dexlib2.immutable.reference.ImmutableMethodReference;
import org.jf.dexlib2.rewriter.*;
import org.jf.dexlib2.writer.io.FileDataStore;
import org.jf.dexlib2.writer.pool.DexPool;

/** Keep the stock conversion for live arrays. An unready Recents service can return null. */
public final class LinkRunningTasks {
    static final String PROXY = "Lcom/android/quickstep/SystemUiProxy;";
    static final String FIX = "Lcom/android/quickstep/ZunoRunningTasks;";
    static final ImmutableMethodReference ORIGINAL = reference("Ljava/util/Arrays;");
    static final ImmutableMethodReference PATCHED = reference(FIX);
    static int matches;

    static ImmutableMethodReference reference(String owner) {
        return new ImmutableMethodReference(owner, "asList", List.of("[Ljava/lang/Object;"), "Ljava/util/List;");
    }

    static Instruction adapt(Instruction instruction) {
        if (!(instruction instanceof ReferenceInstruction call) || !ORIGINAL.equals(call.getReference()))
            return instruction;
        matches++;
        if (instruction instanceof Instruction35c a && instruction.getOpcode() == Opcode.INVOKE_STATIC && a.getRegisterCount() == 1)
            return new ImmutableInstruction35c(Opcode.INVOKE_STATIC, 1, a.getRegisterC(), 0, 0, 0, 0, PATCHED);
        if (instruction instanceof Instruction3rc a && instruction.getOpcode() == Opcode.INVOKE_STATIC_RANGE && a.getRegisterCount() == 1)
            return new ImmutableInstruction3rc(Opcode.INVOKE_STATIC_RANGE, a.getStartRegister(), 1, PATCHED);
        throw new IllegalStateException("Unexpected Arrays.asList invocation");
    }

    public static void main(String[] args) throws Exception {
        DexBackedDexFile dex;
        try (InputStream in = new BufferedInputStream(new FileInputStream(args[0]))) {
            dex = DexBackedDexFile.fromInputStream(null, in);
        }
        if (dex.getClasses().stream().noneMatch(c -> PROXY.equals(c.getType()))) return;
        DexRewriter fix = new DexRewriter(new RewriterModule() {
            @Override public Rewriter<Method> getMethodRewriter(Rewriters rewriters) {
                MethodRewriter changed = new MethodRewriter(rewriters);
                return method -> "getRunningTasks".equals(method.getName()) ? changed.rewrite(method) : method;
            }
            @Override public Rewriter<Instruction> getInstructionRewriter(Rewriters rewriters) {
                return LinkRunningTasks::adapt;
            }
        });
        DexPool pool = new DexPool(dex.getOpcodes());
        for (ClassDef cls : dex.getClasses()) {
            if (FIX.equals(cls.getType())) throw new IllegalStateException("Already patched");
            pool.internClass(PROXY.equals(cls.getType()) ? ImmutableClassDef.of(fix.getClassDefRewriter().rewrite(cls)) : cls);
        }
        if (matches != 1) throw new IllegalStateException("Expected one getRunningTasks list conversion, found " + matches);
        FileDataStore dest = new FileDataStore(new File(args[1]));
        try { pool.writeTo(dest); } finally { dest.close(); }
        System.out.println("Linked one null-safe SystemUiProxy.getRunningTasks conversion");
    }
}
