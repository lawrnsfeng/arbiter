//! Order lifecycle. Contract: a shipped order is always paid.

#[derive(Default)]
pub struct Order {
    pub paid: bool,
    pub shipped: bool,
}

impl Order {
    pub fn pay(&mut self) -> Result<(), &'static str> {
        if self.shipped {
            return Err("already shipped");
        }
        self.paid = true;
        Ok(())
    }

    pub fn ship(&mut self) -> Result<(), &'static str> {
        if !self.paid {
            return Err("unpaid");
        }
        self.shipped = true;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pay_then_ship() {
        let mut o = Order::default();
        o.pay().unwrap();
        o.ship().unwrap();
        assert!(o.paid && o.shipped);
    }

    #[test]
    fn ship_unpaid_fails() {
        assert!(Order::default().ship().is_err());
    }
}
