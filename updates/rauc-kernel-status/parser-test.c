/* Compile the actual backported source, including its private status parser. */
#include "src/dm.c"
int main(void) {
 const char *valid[]={"V", "V -", "V 0", "V 123456"};
 const char *invalid[]={"", "C", "C -", "C 12", "Vbad", "unknown", " V", "V\t-"};
 for (unsigned i=0;i<G_N_ELEMENTS(valid);++i) {
  GError *e=NULL;g_assert_true(check_status(RAUC_DM_VERITY,valid[i],&e));g_assert_no_error(e);
 }
 for (unsigned i=0;i<G_N_ELEMENTS(invalid);++i) {
  GError *e=NULL;g_assert_false(check_status(RAUC_DM_VERITY,invalid[i],&e));g_assert_nonnull(e);g_clear_error(&e);
 }
 GError *e=NULL;g_assert_true(check_status(RAUC_DM_CRYPT,"",&e));g_assert_no_error(e);
 g_assert_false(check_status(RAUC_DM_CRYPT,"V -",&e));g_assert_nonnull(e);g_clear_error(&e);
 g_print("M12_RAUC_REAL_SOURCE_PARSER_14_CASES_PASS\n");return 0;
}
