import java.io.*;
import java.util.*;
import org.jf.dexlib2.*;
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

/** Incremental linker for the one AppOps query used by LineageOS 20 SystemUI. */
public final class LinkAppOps {
    static final String CONTROLLER = "Lcom/android/systemui/appops/AppOpsControllerImpl;";
    static final String MANAGER = "Landroid/app/AppOpsManager;";
    static final String FIX = "Lcom/android/systemui/appops/ZunoActiveOps;";
    static final String LIST = "Ljava/util/List;";
    static final String QUERY = "getPackagesForOps";
    static final ImmutableMethodReference TARGET =
        new ImmutableMethodReference(FIX, QUERY, List.of(MANAGER, "[I"), LIST);

    static int count;
    static Instruction adapt(Instruction i) {
        if (!(i instanceof ReferenceInstruction ref) ||
            !(ref.getReference() instanceof MethodReference method) ||
            !MANAGER.equals(method.getDefiningClass()) || !QUERY.equals(method.getName()) ||
            !LIST.equals(method.getReturnType()) || !List.of("[I").equals(method.getParameterTypes()))
            return i;
        count++;
        if (i instanceof Instruction35c a && i.getOpcode() == Opcode.INVOKE_VIRTUAL && a.getRegisterCount() == 2)
            return new ImmutableInstruction35c(Opcode.INVOKE_STATIC, 2, a.getRegisterC(),
                a.getRegisterD(), 0, 0, 0, TARGET);
        if (i instanceof Instruction3rc a && i.getOpcode() == Opcode.INVOKE_VIRTUAL_RANGE && a.getRegisterCount() == 2)
            return new ImmutableInstruction3rc(Opcode.INVOKE_STATIC_RANGE, a.getStartRegister(), 2, TARGET);
        throw new IllegalStateException("Unexpected AppOps call format");
    }

    public static void main(String[] args) throws Exception {
        DexBackedDexFile dex;
        try (InputStream in = new BufferedInputStream(new FileInputStream(args[0]))) {
            dex = DexBackedDexFile.fromInputStream(null, in);
        }
        if (dex.getClasses().stream().noneMatch(c -> CONTROLLER.equals(c.getType()))) return;
        DexRewriter fix = new DexRewriter(new RewriterModule() {
            @Override public Rewriter<Instruction> getInstructionRewriter(Rewriters rewriters) {
                return LinkAppOps::adapt;
            }
        });
        DexPool pool = new DexPool(dex.getOpcodes());
        for (ClassDef cls : dex.getClasses()) {
            if (FIX.equals(cls.getType())) throw new IllegalStateException("Already patched");
            pool.internClass(CONTROLLER.equals(cls.getType())
                ? ImmutableClassDef.of(fix.getClassDefRewriter().rewrite(cls)) : cls);
        }
        if (count != 1) throw new IllegalStateException("Expected one AppOps list query, found " + count);
        FileDataStore dest = new FileDataStore(new File(args[1]));
        try { pool.writeTo(dest); } finally { dest.close(); }
        System.out.println("Linked exactly one null-safe AppOps query");
    }
}
