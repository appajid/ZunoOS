#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    StaleInstance,
    Conflict,
    RevisionExhausted,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct State {
    pub epoch: u64,
    pub revision: u32,
    pub reduced_motion: bool,
}

impl State {
    pub fn new(epoch: u64) -> Self {
        assert_ne!(epoch, 0);
        Self {
            epoch,
            revision: 0,
            reduced_motion: false,
        }
    }

    pub fn set(&mut self, value: bool, epoch: u64, revision: u32) -> Result<(), Error> {
        if epoch != self.epoch {
            return Err(Error::StaleInstance);
        }
        if revision != self.revision {
            return Err(Error::Conflict);
        }
        if value != self.reduced_motion {
            let next = self
                .revision
                .checked_add(1)
                .ok_or(Error::RevisionExhausted)?;
            self.revision = next;
            self.reduced_motion = value;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn state_changes_are_versioned() {
        let mut s = State::new(42);
        assert_eq!(s.set(true, 42, 0), Ok(()));
        assert_eq!(s.revision, 1);
        assert!(s.reduced_motion);
    }
    #[test]
    fn stale_writes_do_not_mutate() {
        let mut s = State::new(42);
        s.set(true, 42, 0).unwrap();
        let before = s;
        assert_eq!(s.set(false, 42, 0), Err(Error::Conflict));
        assert_eq!(s, before);
    }
    #[test]
    fn restarts_invalidate_old_epochs() {
        let mut s = State::new(99);
        let before = s;
        assert_eq!(s.set(true, 42, 0), Err(Error::StaleInstance));
        assert_eq!(s, before);
    }
    #[test]
    fn same_value_is_idempotent() {
        let mut s = State::new(42);
        assert_eq!(s.set(false, 42, 0), Ok(()));
        assert_eq!(s.revision, 0);
    }
    #[test]
    fn overflow_is_transactional() {
        let mut s = State {
            epoch: 42,
            revision: u32::MAX,
            reduced_motion: false,
        };
        let before = s;
        assert_eq!(s.set(true, 42, u32::MAX), Err(Error::RevisionExhausted));
        assert_eq!(s, before);
        assert_eq!(s.set(false, 42, u32::MAX), Ok(()));
    }
}
